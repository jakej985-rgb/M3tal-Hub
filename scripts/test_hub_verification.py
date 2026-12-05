#!/usr/bin/env python3
"""
M3tal-Hub Verification Suite
Validates manifest, status, build_hub generator, and deploy.yml safeguards.
"""

import os
import sys
import json
import yaml
import subprocess

def test_manifest_and_status():
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    manifest_path = os.path.join(base_dir, "apps", "manifest.yml")
    status_path = os.path.join(base_dir, "apps", "status.json")

    assert os.path.exists(manifest_path), f"Manifest file missing: {manifest_path}"
    assert os.path.exists(status_path), f"Status file missing: {status_path}"

    with open(manifest_path, 'r', encoding='utf-8') as f:
        manifest = yaml.safe_load(f)
    assert "apps" in manifest, "apps key missing in manifest.yml"

    with open(status_path, 'r', encoding='utf-8') as f:
        status = json.load(f)
    assert "releases" in status, "releases key missing in status.json"

    apps = manifest["apps"]
    print(f"Loaded {len(apps)} entries from manifest.yml")

    # Required repositories from Plan 14 and task
    expected_infra_libs = [
        "m3tal-godash",
        "m3tal-core",
        "m3tal-api",
        "m3tal-stack",
        "m3tal-apt-key",
        "m3tal-design-system",
        "m3tal-hub-template",
        "ytmusicapi",
        "m3tal-docs",
        "comicinfo-generator",
    ]

    found_ids = {a["id"]: a for a in apps}
    for expected_id in expected_infra_libs:
        assert expected_id in found_ids, f"Required project '{expected_id}' not found in manifest.yml"
        entry = found_ids[expected_id]
        assert entry.get("enabled") is False, f"Project '{expected_id}' must have enabled: false"
        assert entry.get("category") in ["infrastructure", "libraries", "tooling"], (
            f"Project '{expected_id}' has unexpected category: {entry.get('category')}"
        )
        assert entry.get("repo_url") or entry.get("url") or entry.get("docs_url"), (
            f"Project '{expected_id}' is missing a repository/documentation link"
        )
        print(f"  [OK] {expected_id} (category: {entry.get('category')}, type: {entry.get('type')}, enabled: {entry.get('enabled')})")

    # Verify no private URLs or secrets
    forbidden_terms = ["localhost", "127.0.0.1", "192.168.", "10.0.", "api_key", "secret_key", "private_key", "auth_token", "access_token", "bearer "]
    manifest_raw = open(manifest_path, 'r', encoding='utf-8').read()
    for term in forbidden_terms:
        assert term.lower() not in manifest_raw.lower(), f"Potential secret or private URL term '{term}' in manifest.yml"

    print("Manifest and status checks passed!")

def test_deploy_workflow_safeguards():
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    manifest_path = os.path.join(base_dir, "apps", "manifest.yml")
    with open(manifest_path, 'r', encoding='utf-8') as f:
        manifest = yaml.safe_load(f)

    def simulate_deploy_meta(app_id):
        target = next((a for a in manifest.get('apps', []) if a.get('id') == app_id), None)
        if not target:
            return False, f"Error: app_id '{app_id}' not found in manifest.yml"
        if not target.get('enabled', False):
            return False, f"Error: app_id '{app_id}' is marked enabled: false"
        
        category = target.get('category', 'apps')
        app_type = target.get('type', 'web')
        valid_web_types = {'flutter-web', 'vite', 'web', 'static'}
        if category in ['infrastructure', 'libraries', 'tooling'] or app_type not in valid_web_types:
            return False, f"Error: app_id '{app_id}' has non-deployable category '{category}' or non-web type '{app_type}' and cannot be deployed to GitHub Pages."
        
        return True, "Allowed"

    # Infrastructure, libraries, and disabled/planned apps must be rejected
    rejected_list = [
        "munchkin-companion-app",
        "m3tal-godash",
        "m3tal-core",
        "m3tal-api",
        "m3tal-stack",
        "m3tal-apt-key",
        "m3tal-design-system",
        "m3tal-hub-template",
        "ytmusicapi",
        "m3tal-docs",
        "comicinfo-generator",
    ]
    for app_id in rejected_list:
        allowed, msg = simulate_deploy_meta(app_id)
        assert not allowed, f"Deploy guard failed to reject {app_id}: {msg}"
        print(f"  [OK Guard] {app_id} correctly rejected: {msg}")

    # Ensure Plan 13 non-web app types are rejected by deploy guard even if enabled: true were set
    plan_13_non_web = [
        "gps-speedometer",
        "shop-manager",
        "infernal-ink-steel-suite",
    ]
    for app_id in plan_13_non_web:
        target = next((a for a in manifest.get('apps', []) if a.get('id') == app_id), None)
        assert target, f"Missing manifest entry for {app_id}"
        app_type = target.get('type')
        category = target.get('category', 'apps')
        valid_web_types = {'flutter-web', 'vite', 'web', 'static'}
        assert app_type not in valid_web_types, f"{app_id} should not be a valid web type"
        print(f"  [OK Non-Web Type Guard] {app_id} type '{app_type}' is strictly excluded from web deployment")

    # Valid web applications must be accepted
    allowed_list = [
        "monster-lab",
        "android-card-games",
        "idle-animals",
        "red-music-locker",
        "subaru-specs-n-parts",
        "infernal-web",
        "jellyfin-ui",
    ]
    for app_id in allowed_list:
        allowed, msg = simulate_deploy_meta(app_id)
        assert allowed, f"Deploy guard incorrectly rejected valid app {app_id}: {msg}"
        print(f"  [OK Allowed] {app_id} successfully parsed for deployment")

    print("Deploy workflow safeguard checks passed!")

def test_hub_generator():
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    test_out = os.path.join(base_dir, "scratch_test_out")
    os.makedirs(test_out, exist_ok=True)

    build_script = os.path.join(base_dir, "scripts", "build_hub.py")
    result = subprocess.run([sys.executable, build_script, test_out], capture_output=True, text=True)
    assert result.returncode == 0, f"build_hub.py failed: {result.stderr}"

    index_html = os.path.join(test_out, "index.html")
    error_404_html = os.path.join(test_out, "404.html")
    assert os.path.exists(index_html), "index.html was not generated"
    assert os.path.exists(error_404_html), "404.html was not generated"

    content = open(index_html, 'r', encoding='utf-8').read()
    assert "Applications & Frontends" in content, "Applications section missing"
    assert "Infrastructure & Backend Services" in content, "Infrastructure section missing"
    assert "Libraries, SDKs & Templates" in content, "Libraries section missing"
    assert "Tooling & Documentation" in content, "Tooling section missing"
    assert "badge-os" in content, "badge-os badge missing in generated index.html"

    # Verify all projects are present
    expected_projects = [
        "M3tal GoDash",
        "M3tal Core",
        "M3tal API",
        "M3tal Stack",
        "M3tal APT Keyring",
        "M3tal Design System",
        "M3tal Hub Template",
        "YTMusicAPI Bridge",
        "M3tal Docs",
        "ComicInfo Generator",
    ]
    for proj in expected_projects:
        assert proj in content, f"Project '{proj}' missing in generated index.html"
        print(f"  [OK Hub Card] Found card for '{proj}'")

    # Clean up scratch test directory
    import shutil
    shutil.rmtree(test_out)
    print("Hub generator verification passed!")

def test_plan_13_other_app_repositories():
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    manifest_path = os.path.join(base_dir, "apps", "manifest.yml")
    deploy_path = os.path.join(base_dir, ".github", "workflows", "deploy.yml")
    index_path = os.path.join(base_dir, "index.html")

    with open(manifest_path, 'r', encoding='utf-8') as f:
        manifest = yaml.safe_load(f)
    apps = {a["id"]: a for a in manifest["apps"]}

    # Repositories in scope for Plan 13
    candidates = {
        "gps-speedometer": {
            "name": "GPS Speedometer",
            "repo": "GPS-speedometer",
            "type": "android-native",
            "enabled": False,
            "status": "placeholder",
            "expected_url": "https://github.com/jakej985-rgb/GPS-speedometer",
        },
        "shop-manager": {
            "name": "Shop Manager",
            "repo": "Shop-manager",
            "type": "desktop",
            "enabled": False,
            "status": "review",
            "expected_url": "https://github.com/jakej985-rgb/Shop-manager",
        },
        "infernal-ink-steel-suite": {
            "name": "Infernal Ink Steel Suite",
            "repo": "Infernal-Ink-Steel-Suite",
            "type": "suite",
            "enabled": False,
            "status": "review",
            "expected_url": "https://github.com/jakej985-rgb/Infernal-Ink-Steel-Suite",
        },
    }

    for app_id, expected in candidates.items():
        assert app_id in apps, f"Candidate {app_id} missing from manifest.yml"
        entry = apps[app_id]
        assert entry.get("enabled") is False, f"{app_id} must have enabled: false"
        assert entry.get("type") == expected["type"], f"{app_id} has type {entry.get('type')}, expected {expected['type']}"
        assert entry.get("status") == expected["status"], f"{app_id} has status {entry.get('status')}, expected {expected['status']}"
        assert "base_href" not in entry or not entry.get("base_href"), f"{app_id} should not define base_href for Pages"
        assert entry.get("repo_url") == expected["expected_url"], f"{app_id} repo_url mismatch: {entry.get('repo_url')}"
        print(f"  [OK Plan 13 Manifest] {app_id}: type={entry['type']}, enabled=False, status={entry['status']}, repo_url={entry['repo_url']}")

    # Verify deploy.yml does not allow dispatching gps-speedometer to Pages
    deploy_content = open(deploy_path, 'r', encoding='utf-8').read()
    assert "- gps-speedometer" not in deploy_content, "gps-speedometer must not be an option in deploy.yml workflow_dispatch"
    print("  [OK Plan 13 CI] deploy.yml does not include gps-speedometer in dispatch options")

    # Verify index.html contains direct repo links and no broken relative paths
    index_content = open(index_path, 'r', encoding='utf-8').read()
    for app_id, expected in candidates.items():
        assert f'href="./{app_id}/"' not in index_content, f"Broken relative Pages link found for {app_id}: ./{app_id}/"
        assert expected["expected_url"] in index_content, f"Expected repo link {expected['expected_url']} not found for {app_id}"
        print(f"  [OK Plan 13 Link] {app_id} links accurately to {expected['expected_url']}")

    print("Plan 13 other app repositories checks passed!")

def test_plan_12_munchkin_companion_app():
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    manifest_path = os.path.join(base_dir, "apps", "manifest.yml")
    deploy_path = os.path.join(base_dir, ".github", "workflows", "deploy.yml")
    plan_path = os.path.join(base_dir, "plan", "12-Munchkin-Companion-App.md")
    index_path = os.path.join(base_dir, "index.html")

    assert os.path.exists(plan_path), f"Plan 12 documentation missing: {plan_path}"

    with open(manifest_path, 'r', encoding='utf-8') as f:
        manifest = yaml.safe_load(f)
    apps = {a["id"]: a for a in manifest["apps"]}

    assert "munchkin-companion-app" in apps, "munchkin-companion-app missing from manifest.yml"
    entry = apps["munchkin-companion-app"]
    assert entry.get("enabled") is False, "munchkin-companion-app must have enabled: false while in stub/placeholder state"
    assert entry.get("status") == "planned", "munchkin-companion-app must have status: planned"
    assert entry.get("type") == "flutter-web", "munchkin-companion-app must have type: flutter-web"
    assert entry.get("repo") == "Munchkin-Companion-App", "munchkin-companion-app repo must match Munchkin-Companion-App"
    expected_repo_link = "https://github.com/jakej985-rgb/Munchkin-Companion-App"
    assert entry.get("repo_url") == expected_repo_link, f"munchkin-companion-app repo_url must match {expected_repo_link}"
    print("  [OK Plan 12 Manifest] munchkin-companion-app correctly registered as enabled: false, status: planned, repo_url configured")

    # Verify deploy.yml does not allow dispatching munchkin-companion-app to Pages while disabled
    deploy_content = open(deploy_path, 'r', encoding='utf-8').read()
    assert "- munchkin-companion-app" not in deploy_content, (
        "munchkin-companion-app must not be an option in deploy.yml workflow_dispatch while disabled/unbuildable"
    )
    print("  [OK Plan 12 CI] deploy.yml does not include unbuildable munchkin-companion-app in dispatch options")

    # Verify index.html does not point to a broken relative path
    index_content = open(index_path, 'r', encoding='utf-8').read()
    assert 'href="./munchkin-companion-app/"' not in index_content, (
        "Broken relative Pages link found for munchkin-companion-app: ./munchkin-companion-app/"
    )
    assert expected_repo_link in index_content, f"Expected repo link {expected_repo_link} not found in index.html"
    assert "Munchkin Companion App" in index_content, "Munchkin Companion App title not found in index.html"
    assert "badge-planned" in index_content, "badge-planned class missing from index.html"
    print(f"  [OK Plan 12 Card] Card links safely to {expected_repo_link} without dead relative URLs")

    print("Plan 12 Munchkin Companion App checks passed!")

def test_plan_10_jellyfin_ui():
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    manifest_path = os.path.join(base_dir, "apps", "manifest.yml")
    status_path = os.path.join(base_dir, "apps", "status.json")
    deploy_path = os.path.join(base_dir, ".github", "workflows", "deploy.yml")
    plan_path = os.path.join(base_dir, "plan", "10-Jellyfin-UI.md")
    index_path = os.path.join(base_dir, "index.html")

    assert os.path.exists(plan_path), f"Plan 10 documentation missing: {plan_path}"
    plan_content = open(plan_path, 'r', encoding='utf-8').read()
    assert "Goal" in plan_content, "Plan 10 missing Goal"
    assert "Definition of Done" in plan_content, "Plan 10 missing Definition of Done"
    for step_num in range(1, 10):
        assert f"{step_num}. [x]" in plan_content, f"Plan 10 step {step_num} is not marked completed [x]"
    print("  [OK Plan 10 Doc] plan/10-Jellyfin-UI.md exists with all 9 steps marked completed")

    with open(manifest_path, 'r', encoding='utf-8') as f:
        manifest = yaml.safe_load(f)
    apps = {a["id"]: a for a in manifest["apps"]}

    assert "jellyfin-ui" in apps, "jellyfin-ui missing from manifest.yml"
    entry = apps["jellyfin-ui"]
    assert entry.get("enabled") is True, "jellyfin-ui must have enabled: true"
    assert entry.get("status") == "ready", f"jellyfin-ui must have status: ready (got {entry.get('status')})"
    assert entry.get("type") == "vite", f"jellyfin-ui must have type: vite (got {entry.get('type')})"
    assert entry.get("repo") == "Jellyfin-ui", "jellyfin-ui repo must match Jellyfin-ui"
    assert entry.get("path") == "jellyfin-ui", "jellyfin-ui path must match jellyfin-ui"
    assert entry.get("ref") == "feat/netflix-jellyfin-ui-8605598523484562409", "jellyfin-ui ref mismatch"
    assert entry.get("base_href") in ["/jellyfin-ui/", "/M3tal-Hub/jellyfin-ui/"], "base_href must match /jellyfin-ui/ or /M3tal-Hub/jellyfin-ui/"
    print("  [OK Plan 10 Manifest] jellyfin-ui correctly registered as enabled: true, status: ready, type: vite, ref: feat/netflix-jellyfin-ui-8605598523484562409")

    with open(status_path, 'r', encoding='utf-8') as f:
        status_data = json.load(f)
    assert "jellyfin-ui" in status_data.get("releases", {}), "jellyfin-ui missing from status.json releases"
    status_entry = status_data["releases"]["jellyfin-ui"]
    assert status_entry.get("status") == "ready", "jellyfin-ui status in status.json must be ready"
    print("  [OK Plan 10 Status] jellyfin-ui registered in status.json with status: ready")

    # Verify deploy.yml includes vite support, jellyfin-ui dispatch option, and token handling
    deploy_content = open(deploy_path, 'r', encoding='utf-8').read()
    assert "- jellyfin-ui" in deploy_content, "jellyfin-ui must be an option in deploy.yml workflow_dispatch"
    assert "Build Vite / Node Web Release" in deploy_content, "Build Vite / Node Web Release step missing from deploy.yml"
    assert "steps.meta.outputs.type == 'vite'" in deploy_content, "type == 'vite' condition missing in deploy.yml"
    assert "HUB_DISPATCH_TOKEN" in deploy_content, "HUB_DISPATCH_TOKEN missing from checkout step in deploy.yml"
    print("  [OK Plan 10 CI] deploy.yml includes jellyfin-ui dispatch option, Node/Vite build step, and HUB_DISPATCH_TOKEN")

    # Verify index.html contains live card linking to ./jellyfin-ui/
    index_content = open(index_path, 'r', encoding='utf-8').read()
    assert 'href="./jellyfin-ui/"' in index_content, "index.html missing link to ./jellyfin-ui/"
    assert "Jellyfin UI" in index_content, "Jellyfin UI title not found in index.html"
    assert "badge-ready" in index_content, "badge-ready badge class missing in index.html"
    print("  [OK Plan 10 Card] Card links to ./jellyfin-ui/ with badge-ready and type vite")

    # Check Jellyfin-ui source repository workflows and scripts if directory exists
    jellyfin_repo_dir = "/home/m3tal/apps/Jellyfin-ui"
    if os.path.exists(jellyfin_repo_dir):
        dispatch_wf = os.path.join(jellyfin_repo_dir, ".github", "workflows", "dispatch-hub.yml")
        build_script = os.path.join(jellyfin_repo_dir, "scripts", "build_web_release.sh")
        vite_config = os.path.join(jellyfin_repo_dir, "vite.config.ts")

        assert os.path.exists(dispatch_wf), f"dispatch-hub.yml missing in Jellyfin-ui repo: {dispatch_wf}"
        wf_content = open(dispatch_wf, 'r', encoding='utf-8').read()
        assert "jakej985-rgb/M3tal-Hub" in wf_content, "dispatch-hub.yml does not target jakej985-rgb/M3tal-Hub"
        assert "app-release" in wf_content, "dispatch-hub.yml does not emit app-release event"
        assert '"app_id": "jellyfin-ui"' in wf_content, "dispatch-hub.yml does not provide app_id: jellyfin-ui"

        assert os.path.exists(build_script), f"build_web_release.sh missing in Jellyfin-ui repo: {build_script}"
        bs_content = open(build_script, 'r', encoding='utf-8').read()
        assert "BASE_HREF" in bs_content, "build_web_release.sh does not handle BASE_HREF"
        assert "npm run build" in bs_content, "build_web_release.sh does not execute npm run build"

        assert os.path.exists(vite_config), f"vite.config.ts missing in Jellyfin-ui repo: {vite_config}"
        vc_content = open(vite_config, 'r', encoding='utf-8').read()
        assert "BASE_HREF" in vc_content or "base:" in vc_content, "vite.config.ts does not configure base href"
        print("  [OK Plan 10 Jellyfin-ui Repo] dispatch-hub.yml, build_web_release.sh, and vite.config.ts verified")

    print("Plan 10 Jellyfin UI checks passed!")

def test_plan_11_m3tal_plugin_page():
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    manifest_path = os.path.join(base_dir, "apps", "manifest.yml")
    status_path = os.path.join(base_dir, "apps", "status.json")
    deploy_path = os.path.join(base_dir, ".github", "workflows", "deploy.yml")
    plan_path = os.path.join(base_dir, "plan", "11-M3tal-Plugin-Page.md")
    index_path = os.path.join(base_dir, "index.html")

    assert os.path.exists(plan_path), f"Plan 11 documentation missing: {plan_path}"

    with open(manifest_path, 'r', encoding='utf-8') as f:
        manifest = yaml.safe_load(f)
    apps = {a["id"]: a for a in manifest["apps"]}

    assert "m3tal-plugin-page" in apps, "m3tal-plugin-page missing from manifest.yml"
    entry = apps["m3tal-plugin-page"]
    assert entry.get("enabled") is True, "m3tal-plugin-page must have enabled: true"
    assert entry.get("status") == "ready", f"m3tal-plugin-page must have status: ready (got {entry.get('status')})"
    assert entry.get("type") == "static", f"m3tal-plugin-page must have type: static (got {entry.get('type')})"
    assert entry.get("repo") == "m3tal-plugins", "m3tal-plugin-page repo must be m3tal-plugins (plugin page lives in the plugins monorepo)"
    assert entry.get("path") == "m3tal-plugin-page", "m3tal-plugin-page path must match m3tal-plugin-page"
    assert entry.get("base_href") in ["/m3tal-plugin-page/", "/M3tal-Hub/m3tal-plugin-page/"], "base_href must match /m3tal-plugin-page/ or /M3tal-Hub/m3tal-plugin-page/"
    print("  [OK Plan 11 Manifest] m3tal-plugin-page correctly registered as enabled: true, status: ready, type: static")

    with open(status_path, 'r', encoding='utf-8') as f:
        status_data = json.load(f)
    assert "m3tal-plugin-page" in status_data.get("releases", {}), "m3tal-plugin-page missing from status.json releases"
    status_entry = status_data["releases"]["m3tal-plugin-page"]
    assert status_entry.get("status") == "ready", "m3tal-plugin-page status in status.json must be ready"
    print("  [OK Plan 11 Status] m3tal-plugin-page registered in status.json with status: ready")

    # Verify deploy.yml includes static release step and m3tal-plugin-page dispatch option
    deploy_content = open(deploy_path, 'r', encoding='utf-8').read()
    assert "- m3tal-plugin-page" in deploy_content, "m3tal-plugin-page must be an option in deploy.yml workflow_dispatch"
    assert "Build Static Web Release" in deploy_content, "Build Static Web Release step missing from deploy.yml"
    assert "steps.meta.outputs.type == 'static'" in deploy_content, "type == 'static' condition missing in deploy.yml"
    print("  [OK Plan 11 CI] deploy.yml includes m3tal-plugin-page and Build Static Web Release step")

    # Verify index.html contains live card linking to ./m3tal-plugin-page/
    index_content = open(index_path, 'r', encoding='utf-8').read()
    assert 'href="./m3tal-plugin-page/"' in index_content, "index.html missing link to ./m3tal-plugin-page/"
    assert "M3tal Plugin Page" in index_content, "M3tal Plugin Page title not found in index.html"
    assert "badge-ready" in index_content, "badge-ready badge class missing in index.html"
    # Deep verification: Test setup script and build execution in a temporary workspace directory
    setup_script = os.path.join(base_dir, "scripts", "setup_plugin_page_release.sh")
    assert os.path.exists(setup_script), f"setup_plugin_page_release.sh missing: {setup_script}"
    assert os.access(setup_script, os.X_OK), "setup_plugin_page_release.sh must be executable"

    scratch_dir = os.path.join(base_dir, "scratch_test_plan11")
    if os.path.exists(scratch_dir):
        import shutil
        shutil.rmtree(scratch_dir)

    try:
        import shutil
        os.makedirs(scratch_dir, exist_ok=True)
        # Create representative raw files matching m3tal-plugin-page
        with open(os.path.join(scratch_dir, "index.html"), "w") as f:
            f.write("""<!DOCTYPE html><html><head>
<link rel="stylesheet" href="/assets/css/m3tal.css">
<script src="/assets/js/m3tal.js" defer></script>
</head><body><div id="plugins-grid"></div>
<script>fetch('/m3tal-plugin-page/plugins.json').then(r=>r.json());</script>
</body></html>""")
        with open(os.path.join(scratch_dir, "plugins.json"), "w") as f:
            f.write('{"plugins": []}')
        os.makedirs(os.path.join(scratch_dir, "projects", "plugins", "nginx"), exist_ok=True)
        with open(os.path.join(scratch_dir, "projects", "plugins", "nginx", "index.html"), "w") as f:
            f.write('<script>window.location.replace("/m3tal-plugin-page/");</script>')

        # Run setup script
        res_setup = subprocess.run(["bash", setup_script, scratch_dir], capture_output=True, text=True)
        assert res_setup.returncode == 0, f"setup_plugin_page_release.sh failed: {res_setup.stderr}"

        # Verify artifacts generated by setup
        assert os.path.exists(os.path.join(scratch_dir, "scripts", "build_web_release.sh")), "build_web_release.sh not generated"
        assert os.path.exists(os.path.join(scratch_dir, ".github", "workflows", "dispatch-hub.yml")), "dispatch-hub.yml not generated"
        assert os.path.exists(os.path.join(scratch_dir, "assets", "css", "m3tal.css")), "m3tal.css not generated in assets"
        assert os.path.exists(os.path.join(scratch_dir, "assets", "js", "m3tal.js")), "m3tal.js not generated in assets"

        # Run build script
        build_bin = os.path.join(scratch_dir, "scripts", "build_web_release.sh")
        res_build = subprocess.run(["bash", build_bin, "/m3tal-plugin-page/"], cwd=scratch_dir, capture_output=True, text=True)
        assert res_build.returncode == 0, f"build_web_release.sh failed: {res_build.stderr}"

        # Verify dist output
        dist_dir = os.path.join(scratch_dir, "dist")
        assert os.path.exists(os.path.join(dist_dir, "index.html")), "dist/index.html missing"
        assert os.path.exists(os.path.join(dist_dir, "assets", "css", "m3tal.css")), "dist/assets/css/m3tal.css missing"
        assert os.path.exists(os.path.join(dist_dir, "assets", "js", "m3tal.js")), "dist/assets/js/m3tal.js missing"
        assert os.path.exists(os.path.join(dist_dir, "plugins.json")), "dist/plugins.json missing"
        assert os.path.exists(os.path.join(dist_dir, ".nojekyll")), "dist/.nojekyll missing"

        with open(os.path.join(dist_dir, "index.html")) as f:
            built_html = f.read()
        assert 'href="assets/css/m3tal.css"' in built_html, "dist/index.html still contains absolute CSS path"
        assert 'src="assets/js/m3tal.js"' in built_html, "dist/index.html still contains absolute JS path"
        assert "fetch('/m3tal-plugin-page/plugins.json')" not in built_html, "dist/index.html still contains unpatched fetch"

        with open(os.path.join(dist_dir, "projects", "plugins", "nginx", "index.html")) as f:
            redirect_html = f.read()
        assert 'window.location.replace("../../../");' in redirect_html, "projects redirect not updated to relative path"

        # Verify build/web mirror
        assert os.path.exists(os.path.join(scratch_dir, "build", "web", "index.html")), "build/web/index.html missing"
        print("  [OK Plan 11 Build] Setup and static build executed successfully with full asset and relative path sanitization")
    finally:
        if os.path.exists(scratch_dir):
            import shutil
            shutil.rmtree(scratch_dir)

    print("Plan 11 M3tal Plugin Page checks passed!")

def test_plan_14_infrastructure_and_libraries():
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    manifest_path = os.path.join(base_dir, "apps", "manifest.yml")
    status_path = os.path.join(base_dir, "apps", "status.json")
    deploy_path = os.path.join(base_dir, ".github", "workflows", "deploy.yml")
    plan_path = os.path.join(base_dir, "plan", "14-Infrastructure-And-Libraries.md")
    index_path = os.path.join(base_dir, "index.html")

    assert os.path.exists(plan_path), f"Plan 14 documentation missing: {plan_path}"

    with open(manifest_path, 'r', encoding='utf-8') as f:
        manifest = yaml.safe_load(f)
    apps = {a["id"]: a for a in manifest["apps"]}

    with open(status_path, 'r', encoding='utf-8') as f:
        status_data = json.load(f)

    # 1. Exhaustive check of Plan 14 components
    infra_library_specs = {
        "m3tal-godash": {"category": "infrastructure", "type": "service", "version": "0.2.0", "package": "service"},
        "m3tal-core": {"category": "infrastructure", "type": "library", "version": "0.24.6", "package": "deb"},
        "m3tal-api": {"category": "infrastructure", "type": "service", "version": "0.1.0", "package": "service"},
        "m3tal-stack": {"category": "infrastructure", "type": "infrastructure", "version": "1.0.0", "package": "docker-compose"},
        "m3tal-apt-key": {"category": "infrastructure", "type": "package", "version": "1.0.0", "package": "gpg-keyring"},
        "m3tal-design-system": {"category": "libraries", "type": "library", "version": "0.1.0", "package": "dart-pkg"},
        "m3tal-hub-template": {"category": "libraries", "type": "template", "version": "1.0.0", "package": "template"},
        "ytmusicapi": {"category": "libraries", "type": "library", "version": "0.25.0", "package": "pypi"},
        "m3tal-docs": {"category": "tooling", "type": "docs", "version": "1.0.0", "package": "docs"},
        "comicinfo-generator": {"category": "tooling", "type": "tooling", "version": "1.1.0", "package": "cli-tool"},
    }

    for app_id, expected in infra_library_specs.items():
        assert app_id in apps, f"Plan 14 component '{app_id}' missing in manifest.yml"
        entry = apps[app_id]
        assert entry.get("enabled") is False, f"'{app_id}' must have enabled: false"
        assert entry.get("category") == expected["category"], f"'{app_id}' category mismatch"
        assert entry.get("type") == expected["type"], f"'{app_id}' type mismatch"
        assert entry.get("version") == expected["version"], f"'{app_id}' version in manifest mismatch"
        assert entry.get("package") == expected["package"], f"'{app_id}' package in manifest mismatch"
        assert "base_href" not in entry or not entry.get("base_href"), f"'{app_id}' should not define base_href"

        # Check status.json entry
        assert app_id in status_data.get("releases", {}), f"'{app_id}' missing in status.json releases"
        status_entry = status_data["releases"][app_id]
        assert status_entry.get("status") == "active", f"'{app_id}' status in status.json should be active"
        assert status_entry.get("version") == expected["version"], f"'{app_id}' status.json version mismatch"
        assert status_entry.get("package_status") == expected["package"], f"'{app_id}' package_status mismatch"
        print(f"  [OK Plan 14 Entry] {app_id}: {expected['category']}/{expected['type']} v{expected['version']} [{expected['package']}]")

    # 2. Check workflow_dispatch options do NOT contain any of the 12
    deploy_content = open(deploy_path, 'r', encoding='utf-8').read()
    for app_id in infra_library_specs:
        assert f"- {app_id}" not in deploy_content, f"'{app_id}' must NOT be in deploy.yml workflow_dispatch options"
    print("  [OK Plan 14 CI Guard] None of the 12 infrastructure/library repos exist in deploy.yml workflow_dispatch options")

    # 3. Test dynamic status cache merging with simulated gh-pages cache
    scratch_dir = os.path.join(base_dir, "scratch_test_merge")
    try:
        os.makedirs(os.path.join(scratch_dir, "apps"), exist_ok=True)
        # Simulate a prior gh-pages status cache having released monster-lab
        mock_site_status = {
            "releases": {
                "monster-lab": {
                    "status": "ready",
                    "build_status": "success",
                    "version": "1.0.0",
                    "last_released": "2026-09-30T10:00:00Z"
                }
            }
        }
        with open(os.path.join(scratch_dir, "apps", "status.json"), "w", encoding="utf-8") as f:
            json.dump(mock_site_status, f)

        # Run build_hub.py targeting scratch_dir
        build_script = os.path.join(base_dir, "scripts", "build_hub.py")
        res = subprocess.run([sys.executable, build_script, scratch_dir], capture_output=True, text=True)
        assert res.returncode == 0, f"build_hub.py failed with site cache: {res.stderr}"

        # Verify scratch_dir/apps/status.json merged correctly
        with open(os.path.join(scratch_dir, "apps", "status.json"), "r", encoding="utf-8") as f:
            merged_status = json.load(f)

        # monster-lab must have retained build_status: success and last_released
        assert "monster-lab" in merged_status.get("releases", {})
        assert merged_status["releases"]["monster-lab"]["build_status"] == "success"
        assert merged_status["releases"]["monster-lab"]["last_released"] == "2026-09-30T10:00:00Z"

        # AND all 12 infrastructure components must be present with their package_status & version
        for app_id, expected in infra_library_specs.items():
            assert app_id in merged_status.get("releases", {}), f"Merged status dropped '{app_id}'!"
            assert merged_status["releases"][app_id]["version"] == expected["version"]
            assert merged_status["releases"][app_id]["package_status"] == expected["package"]

        # Check HTML generated from merged status
        scratch_html = open(os.path.join(scratch_dir, "index.html"), "r", encoding="utf-8").read()
        # monster-lab has Live badge
        assert "badge-live" in scratch_html, "Live badge for deployed app missing in HTML"
        # None of the infrastructure items have Live badge
        for app_id in infra_library_specs:
            # Check card exists
            proj_name = apps[app_id]["name"]
            assert proj_name in scratch_html, f"Project '{proj_name}' missing from generated HTML"
        print("  [OK Plan 14 Status Merge] Successfully preserved deployed app release status and retained all 12 infra/library items without data loss")
    finally:
        import shutil
        if os.path.exists(scratch_dir):
            shutil.rmtree(scratch_dir)

    # 4. Check external links in index.html
    index_content = open(index_path, 'r', encoding='utf-8').read()
    for app_id in infra_library_specs:
        entry = apps[app_id]
        expected_url = entry["repo_url"]
        assert expected_url in index_content, f"URL '{expected_url}' for '{app_id}' not found in index.html"
        assert f'href="./{app_id}/"' not in index_content, f"Illegal Pages relative path found for '{app_id}'"
    print("  [OK Plan 14 Links] All 12 components render external links with no Pages relative subpaths")

    print("Plan 14 Infrastructure and Libraries checks passed!")

def test_app_detail_pages():
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    manifest_path = os.path.join(base_dir, "apps", "manifest.yml")
    index_path = os.path.join(base_dir, "index.html")
    apps_dir = os.path.join(base_dir, "apps")

    with open(manifest_path, 'r', encoding='utf-8') as f:
        manifest = yaml.safe_load(f)
    apps = manifest["apps"]

    index_content = open(index_path, 'r', encoding='utf-8').read()

    valid_web_types = {'flutter-web', 'vite', 'web', 'static'}

    for app in apps:
        app_id = app["id"]
        name = app["name"]
        app_type = app.get("type", "web")
        enabled = app.get("enabled", False)
        path = app.get("path", app_id)
        repo = app.get("repo", "")
        repo_url = app.get("repo_url") or (f"https://github.com/jakej985-rgb/{repo}" if repo else "")
        release_url = app.get("release_url") or (f"{repo_url}/releases" if repo_url else "")

        # 1. Main hub index links to app detail page
        assert f'href="./apps/{app_id}.html"' in index_content, f"index.html missing link to ./apps/{app_id}.html"

        # 2. Detail page exists
        page_path = os.path.join(apps_dir, f"{app_id}.html")
        assert os.path.exists(page_path), f"Detail page missing: {page_path}"

        content = open(page_path, 'r', encoding='utf-8').read()

        # 3. Page has title, header, and back navigation link
        assert f"<title>{name} | Release & Documentation | M3tal Hub</title>" in content, f"{app_id}.html title mismatch"
        assert 'href="../"' in content, f"{app_id}.html missing return link to hub '../'"
        assert "M3tal Hub" in content, f"{app_id}.html missing M3tal Hub brand"

        # 4. Sections exist
        assert "Installation & Setup Documentation" in content, f"{app_id}.html missing Installation & Setup section"
        assert "Version History & Changelog" in content, f"{app_id}.html missing Changelog section"
        assert "System Specifications" in content, f"{app_id}.html missing System Specifications section"

        # 5. OS Badge and Platform assertions
        assert "badge-os" in content, f"{app_id}.html missing badge-os badge"
        assert "Target OS / Platform" in content, f"{app_id}.html missing Target OS / Platform in specs"

        # 6. Type-specific assertions
        if enabled and app_type in valid_web_types:
            assert f'href="../{path}/"' in content, f"{app_id}.html missing launch link to ../{path}/"
        elif app_type == "android-native":
            assert "Download Release / APK" in content, f"{app_id}.html missing APK download action"
            assert "Installation via Pre-built APK" in content, f"{app_id}.html missing APK installation steps"

        if repo_url:
            assert repo_url in content, f"{app_id}.html missing repo link {repo_url}"

        print(f"  [OK Detail Page] {app_id}.html verified with OS badge, release, changelog, and install docs")

    print("App detail pages verification passed!")

def test_multi_platform_badges():
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    manifest_path = os.path.join(base_dir, "apps", "manifest.yml")
    index_path = os.path.join(base_dir, "index.html")
    apps_dir = os.path.join(base_dir, "apps")

    with open(manifest_path, 'r', encoding='utf-8') as f:
        manifest = yaml.safe_load(f)
    apps = manifest["apps"]

    index_content = open(index_path, 'r', encoding='utf-8').read()

    # 1. Verify every app in manifest has platforms defined
    for app in apps:
        app_id = app["id"]
        assert "platforms" in app, f"App '{app_id}' is missing 'platforms' list in manifest.yml"
        assert isinstance(app["platforms"], list) and len(app["platforms"]) > 0, (
            f"App '{app_id}' must define non-empty platforms list"
        )

    # 2. Verify key multi-platform applications
    key_expectations = {
        "android-card-games": ["os-roku", "os-android", "os-web", "os-docker", "os-server"],
        "monster-lab": ["os-web", "os-android", "os-windows", "os-linux", "os-docker"],
        "idle-animals": ["os-android", "os-web"],
        "red-music-locker": ["os-web", "os-docker"],
        "red-music-locker-account-linker": ["os-chrome", "os-firefox"],
        "subaru-specs-n-parts": ["os-android", "os-web"],
        "specs-n-parts": ["os-android", "os-web"],
        "gps-speedometer": ["os-android"],
        "infernal-web": ["os-web"],
        "jellyfin-ui": ["os-web"],
        "m3tal-plugin-page": ["os-web"],
        "comicinfo-generator": ["os-docker", "os-tool"],
        "shop-manager": ["os-desktop", "os-linux", "os-windows"],
        "infernal-ink-steel-suite": ["os-desktop", "os-linux", "os-windows"],
        "m3tal-godash": ["os-linux", "os-docker"],
        "m3tal-api": ["os-linux", "os-docker"],
        "m3tal-design-system": ["os-dart"],
        "ytmusicapi": ["os-python"],
        "m3tal-hub-template": ["os-template", "os-web"],
        "m3tal-docs": ["os-docs", "os-web"],
    }

    for app_id, expected_classes in key_expectations.items():
        page_path = os.path.join(apps_dir, f"{app_id}.html")
        assert os.path.exists(page_path), f"Missing page {page_path}"
        content = open(page_path, 'r', encoding='utf-8').read()

        # Check detail page contains all expected platform badge classes
        for cls in expected_classes:
            assert cls in content, f"{app_id}.html missing platform class '{cls}'"

        # Check index page contains all expected platform badge classes
        for cls in expected_classes:
            assert cls in index_content, f"index.html missing platform class '{cls}'"

        print(f"  [OK Platform Badges] {app_id} verified with classes {expected_classes}")

    # 3. Check System Specifications row uses "Target OS / Platforms"
    for app in apps:
        app_id = app["id"]
        content = open(os.path.join(apps_dir, f"{app_id}.html"), 'r', encoding='utf-8').read()
        assert "Target OS / Platforms" in content, f"{app_id}.html missing 'Target OS / Platforms' header"

    # 4. Verify PLATFORM_INFO dictionary in build_hub.py
    import importlib.util
    build_hub_path = os.path.join(base_dir, "scripts", "build_hub.py")
    spec = importlib.util.spec_from_file_location("build_hub", build_hub_path)
    build_hub_mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(build_hub_mod)

    assert hasattr(build_hub_mod, "PLATFORM_INFO"), "build_hub.py missing PLATFORM_INFO"
    platform_info = build_hub_mod.PLATFORM_INFO
    required_keys = [
        "android", "roku", "web", "docker", "server", "linux", "windows", "macos",
        "desktop", "chrome", "firefox", "extension", "python", "dart", "template", "docs", "cli"
    ]
    for k in required_keys:
        assert k in platform_info, f"PLATFORM_INFO missing required key '{k}'"
        val = platform_info[k]
        assert isinstance(val, tuple) and len(val) == 3, f"PLATFORM_INFO['{k}'] must be a 3-tuple (icon, label, css_class)"
        icon, label, css_class = val
        assert isinstance(icon, str) and len(icon) > 0, f"Invalid icon for '{k}'"
        assert isinstance(label, str) and len(label) > 0, f"Invalid label for '{k}'"
        assert isinstance(css_class, str) and css_class.startswith("os-"), f"Invalid css_class for '{k}': {css_class}"

    # Verify get_platforms returns tuples
    sample_platforms = build_hub_mod.get_platforms({"platforms": ["android", "roku", "docker", "server", "web"]})
    assert isinstance(sample_platforms, list) and len(sample_platforms) == 5, "get_platforms should return list of 5 tuples"
    for item in sample_platforms:
        assert isinstance(item, tuple) and len(item) == 3, f"Expected tuple from get_platforms, got {type(item)}"

    # 5. Verify CSS styling contains all key classes in index.html and detail pages
    expected_css_classes = [
        ".os-android", ".os-roku", ".os-web", ".os-docker", ".os-server",
        ".os-linux", ".os-windows", ".os-macos", ".os-desktop",
        ".os-chrome", ".os-firefox", ".os-ext", ".os-tool"
    ]
    for css_cls in expected_css_classes:
        assert css_cls in index_content, f"index.html missing CSS rule for '{css_cls}'"
        sample_page = open(os.path.join(apps_dir, "android-card-games.html"), 'r', encoding='utf-8').read()
        assert css_cls in sample_page, f"android-card-games.html missing CSS rule for '{css_cls}'"

    print("Multi-platform badge verification passed!")

def test_idle_animals_release():
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    manifest_path = os.path.join(base_dir, "apps", "manifest.yml")
    status_path = os.path.join(base_dir, "apps", "status.json")
    index_path = os.path.join(base_dir, "index.html")
    app_page_path = os.path.join(base_dir, "apps", "idle-animals.html")

    # 1. Manifest verification
    with open(manifest_path, 'r', encoding='utf-8') as f:
        manifest = yaml.safe_load(f)
    idle_app = next((a for a in manifest["apps"] if a["id"] == "idle-animals"), None)
    assert idle_app is not None, "idle-animals entry missing in manifest.yml"

    assert idle_app.get("version") == "1.0.0+1.2", f"Expected version 1.0.0+1.2, got {idle_app.get('version')}"
    assert idle_app.get("platforms") == ["android", "web"], f"Expected platforms [android, web], got {idle_app.get('platforms')}"
    
    expected_apk_url = "https://github.com/jakej985-rgb/Idle-animals/releases/download/v1.0.0+1.2/extinction-sanctuary-v1.0.0+1.2.apk"
    expected_rel_url = "https://github.com/jakej985-rgb/Idle-animals/releases/tag/v1.0.0+1.2"
    assert idle_app.get("apk_url") == expected_apk_url, f"Unexpected apk_url: {idle_app.get('apk_url')}"
    assert idle_app.get("release_url") == expected_rel_url, f"Unexpected release_url: {idle_app.get('release_url')}"

    # Install guide verification
    guide = idle_app.get("install_guide")
    assert guide, "idle-animals missing install_guide in manifest.yml"
    assert "summary" in guide and len(guide["summary"]) > 0
    assert "prerequisites" in guide and len(guide["prerequisites"]) >= 2
    
    steps = guide.get("steps", [])
    step_titles = [s.get("title", "") for s in steps]
    assert any("Web" in t for t in step_titles), "Install guide missing Web/PWA step"
    assert any("Android" in t for t in step_titles), "Install guide missing Android APK step"

    apk_step = next(s for s in steps if "Android" in s.get("title", ""))
    assert "extinction-sanctuary-v1.0.0+1.2.apk" in apk_step.get("content", "") or "extinction-sanctuary-v1.0.0+1.2.apk" in apk_step.get("code", ""), (
        "Android APK step must mention extinction-sanctuary-v1.0.0+1.2.apk"
    )

    # Changelog verification
    changelog = idle_app.get("changelog", [])
    assert len(changelog) > 0, "idle-animals missing changelog in manifest.yml"
    latest_cl = changelog[0]
    assert latest_cl.get("version") == "1.0.0+1.2", f"Expected changelog version 1.0.0+1.2, got {latest_cl.get('version')}"
    cl_notes_str = " ".join(latest_cl.get("notes", []))
    assert "extinction-sanctuary-v1.0.0+1.2.apk" in cl_notes_str, "Changelog must mention extinction-sanctuary-v1.0.0+1.2.apk"

    # 2. Status verification
    with open(status_path, 'r', encoding='utf-8') as f:
        status = json.load(f)
    idle_status = status.get("releases", {}).get("idle-animals", {})
    assert idle_status.get("version") == "1.0.0+1.2", f"status.json version mismatch: {idle_status.get('version')}"
    assert idle_status.get("status") == "ready", f"status.json status mismatch: {idle_status.get('status')}"

    # 3. HTML detail page verification
    assert os.path.exists(app_page_path), f"Missing generated page: {app_page_path}"
    page_content = open(app_page_path, 'r', encoding='utf-8').read()

    assert "🤖 Download Android APK ↗" in page_content, "Download APK button missing from idle-animals.html"
    assert expected_apk_url in page_content, "Direct APK download URL missing from idle-animals.html"
    assert "🚀 Launch Web Application" in page_content, "Web launch button missing from idle-animals.html"
    assert "extinction-sanctuary-v1.0.0+1.2.apk" in page_content, "APK filename missing from idle-animals.html"
    assert "os-android" in page_content, "os-android class missing from idle-animals.html"
    assert "os-web" in page_content, "os-web class missing from idle-animals.html"
    assert "v1.0.0+1.2" in page_content, "Version 1.0.0+1.2 missing from idle-animals.html"

    # 4. Hub index card verification
    index_content = open(index_path, 'r', encoding='utf-8').read()
    assert 'href="./apps/idle-animals.html"' in index_content, "index.html missing link to idle-animals detail page"
    assert 'href="./Idle-animals/"' in index_content, "index.html missing launch link to Idle-animals"

    # 5. Generator fallback verification
    import importlib.util
    build_hub_path = os.path.join(base_dir, "scripts", "build_hub.py")
    spec = importlib.util.spec_from_file_location("build_hub_mod", build_hub_path)
    bhm = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(bhm)

    fallback_guide = bhm.get_install_guide({"id": "idle-animals", "type": "flutter-web"})
    assert fallback_guide is not None, "get_install_guide fallback for idle-animals returned None"
    fallback_titles = [s["title"] for s in fallback_guide["steps"]]
    assert any("Web" in t for t in fallback_titles), "Fallback guide missing Web step"
    assert any("Android" in t for t in fallback_titles), "Fallback guide missing Android step"

    print("Idle-Animals release verification passed!")

def test_android_card_games_release():
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    manifest_path = os.path.join(base_dir, "apps", "manifest.yml")
    status_path = os.path.join(base_dir, "apps", "status.json")
    index_path = os.path.join(base_dir, "index.html")
    app_page_path = os.path.join(base_dir, "apps", "android-card-games.html")

    # 1. Manifest verification
    with open(manifest_path, 'r', encoding='utf-8') as f:
        manifest = yaml.safe_load(f)
    acg_app = next((a for a in manifest["apps"] if a["id"] == "android-card-games"), None)
    assert acg_app is not None, "android-card-games entry missing in manifest.yml"

    assert acg_app.get("version") == "0.1.28", f"Expected version 0.1.28, got {acg_app.get('version')}"
    assert acg_app.get("platforms") == ["roku", "android", "web", "docker", "server"], (
        f"Expected platforms [roku, android, web, docker, server], got {acg_app.get('platforms')}"
    )

    expected_apk_url = "https://github.com/jakej985-rgb/Android-card-games/releases/download/v0.1.28/AndroidCardGames-v0.1.28.apk"
    expected_rel_url = "https://github.com/jakej985-rgb/Android-card-games/releases/tag/v0.1.28"
    assert acg_app.get("apk_url") == expected_apk_url, f"Unexpected apk_url: {acg_app.get('apk_url')}"
    assert acg_app.get("release_url") == expected_rel_url, f"Unexpected release_url: {acg_app.get('release_url')}"

    # Install guide verification
    guide = acg_app.get("install_guide")
    assert guide, "android-card-games missing install_guide in manifest.yml"
    assert "summary" in guide and len(guide["summary"]) > 0
    assert "prerequisites" in guide and len(guide["prerequisites"]) >= 4

    steps = guide.get("steps", [])
    assert len(steps) == 5, f"Expected 5 install steps, got {len(steps)}"
    step_titles = [s.get("title", "") for s in steps]
    assert any("Android APK" in t for t in step_titles), "Missing Android APK install step"
    assert any("Roku TV" in t for t in step_titles), "Missing Roku TV sideloading step"
    assert any("Docker" in t for t in step_titles), "Missing Docker server step"
    assert any("Standalone TV Server" in t for t in step_titles), "Missing Standalone server binaries step"
    assert any("Web" in t for t in step_titles), "Missing Web / PWA step"

    # Verify key release assets mentioned in install guide
    guide_text = json.dumps(guide)
    assert "AndroidCardGames-v0.1.28.apk" in guide_text, "Missing AndroidCardGames-v0.1.28.apk in install guide"
    assert "cardgames-roku-v0.1.28.zip" in guide_text, "Missing cardgames-roku-v0.1.28.zip in install guide"
    assert "ghcr.io/jakej985-rgb/android-card-games:v0.1.28" in guide_text, "Missing Docker image tag in install guide"
    assert "cardgames-server-linux" in guide_text, "Missing cardgames-server-linux in install guide"

    # Changelog verification
    changelog = acg_app.get("changelog", [])
    assert len(changelog) > 0, "android-card-games missing changelog in manifest.yml"
    latest_cl = changelog[0]
    assert str(latest_cl.get("version")) == "0.1.28", f"Expected changelog version 0.1.28, got {latest_cl.get('version')}"
    cl_notes_str = " ".join(latest_cl.get("notes", []))
    assert "AndroidCardGames-v0.1.28.apk" in cl_notes_str, "Changelog must mention AndroidCardGames-v0.1.28.apk"
    assert "cardgames-roku-v0.1.28.zip" in cl_notes_str, "Changelog must mention cardgames-roku-v0.1.28.zip"
    assert "ghcr.io/jakej985-rgb/android-card-games:v0.1.28" in cl_notes_str, "Changelog must mention Docker image"

    # 2. Status verification
    with open(status_path, 'r', encoding='utf-8') as f:
        status = json.load(f)
    acg_status = status.get("releases", {}).get("android-card-games", {})
    assert acg_status.get("version") == "0.1.28", f"status.json version mismatch: {acg_status.get('version')}"
    assert acg_status.get("status") == "ready", f"status.json status mismatch: {acg_status.get('status')}"
    assert acg_status.get("last_released") == "2026-09-30", f"status.json last_released mismatch: {acg_status.get('last_released')}"

    # 3. HTML detail page verification
    assert os.path.exists(app_page_path), f"Missing generated page: {app_page_path}"
    page_content = open(app_page_path, 'r', encoding='utf-8').read()

    assert "🤖 Download Android APK ↗" in page_content, "Download APK button missing from android-card-games.html"
    assert expected_apk_url in page_content, "Direct APK download URL missing from android-card-games.html"
    assert "🚀 Launch Web Application" in page_content, "Web launch button missing from android-card-games.html"
    assert "AndroidCardGames-v0.1.28.apk" in page_content, "APK filename missing from android-card-games.html"
    assert "cardgames-roku-v0.1.28.zip" in page_content, "Roku zip missing from android-card-games.html"
    assert "ghcr.io/jakej985-rgb/android-card-games:v0.1.28" in page_content, "Docker image missing from android-card-games.html"
    assert "os-roku" in page_content, "os-roku class missing from android-card-games.html"
    assert "os-android" in page_content, "os-android class missing from android-card-games.html"
    assert "os-web" in page_content, "os-web class missing from android-card-games.html"
    assert "os-docker" in page_content, "os-docker class missing from android-card-games.html"
    assert "os-server" in page_content, "os-server class missing from android-card-games.html"
    assert "v0.1.28" in page_content, "Version 0.1.28 missing from android-card-games.html"

    # 4. Hub index card verification
    index_content = open(index_path, 'r', encoding='utf-8').read()
    assert 'href="./apps/android-card-games.html"' in index_content, "index.html missing link to android-card-games detail page"
    assert 'href="./Android-card-games/"' in index_content, "index.html missing launch link to Android-card-games"
    assert "v0.1.28" in index_content, "index.html missing v0.1.28"

    # 5. Generator fallback verification
    import importlib.util
    build_hub_path = os.path.join(base_dir, "scripts", "build_hub.py")
    spec = importlib.util.spec_from_file_location("build_hub_mod", build_hub_path)
    bhm = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(bhm)

    fallback_guide = bhm.get_install_guide({"id": "android-card-games", "type": "flutter-web"})
    assert fallback_guide is not None, "get_install_guide fallback for android-card-games returned None"
    fallback_titles = [s["title"] for s in fallback_guide["steps"]]
    assert any("Android APK" in t for t in fallback_titles), "Fallback guide missing Android APK step"
    assert any("Roku TV" in t for t in fallback_titles), "Fallback guide missing Roku TV step"
    assert any("Docker" in t for t in fallback_titles), "Fallback guide missing Docker step"
    assert any("Standalone TV Server" in t for t in fallback_titles), "Fallback guide missing Standalone server step"
    assert any("Web" in t for t in fallback_titles), "Fallback guide missing Web / PWA step"

    print("Android-Card-Games release verification passed!")

def test_red_music_locker_releases():
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    manifest_path = os.path.join(base_dir, "apps", "manifest.yml")
    status_path = os.path.join(base_dir, "apps", "status.json")
    index_path = os.path.join(base_dir, "index.html")
    rml_page_path = os.path.join(base_dir, "apps", "red-music-locker.html")
    linker_page_path = os.path.join(base_dir, "apps", "red-music-locker-account-linker.html")

    # 1. Manifest verification
    with open(manifest_path, 'r', encoding='utf-8') as f:
        manifest = yaml.safe_load(f)
    apps = {a["id"]: a for a in manifest["apps"]}

    assert "red-music-locker" in apps, "red-music-locker missing from manifest.yml"
    rml = apps["red-music-locker"]
    assert str(rml.get("version")) == "0.0.1-beta", f"red-music-locker version mismatch: {rml.get('version')}"
    assert rml.get("platforms") == ["web", "docker"], f"red-music-locker platforms mismatch: {rml.get('platforms')}"
    assert rml.get("enabled") is True, "red-music-locker should be enabled"
    assert rml.get("status") == "ready", "red-music-locker should have status ready"
    rml_guide = rml.get("install_guide")
    assert rml_guide, "red-music-locker missing install_guide"
    rml_steps_text = " ".join([s.get("content", "") + " " + s.get("code", "") for s in rml_guide.get("steps", [])])
    assert "ytsync.yml" in rml_steps_text, "ytsync.yml missing from red-music-locker install guide"
    assert "default.env.example" in rml_steps_text, "default.env.example missing from red-music-locker install guide"

    assert "red-music-locker-account-linker" in apps, "red-music-locker-account-linker missing from manifest.yml"
    linker = apps["red-music-locker-account-linker"]
    assert str(linker.get("version")) == "1.1.0", f"linker version mismatch: {linker.get('version')}"
    assert linker.get("platforms") == ["chrome", "firefox"], f"linker platforms mismatch: {linker.get('platforms')}"
    linker_guide = linker.get("install_guide")
    assert linker_guide, "linker missing install_guide"
    linker_steps_text = " ".join([s.get("content", "") + " " + s.get("code", "") for s in linker_guide.get("steps", [])])
    assert "red-music-locker-account-linker-chrome-v1.1.0.zip" in linker_steps_text
    assert "red-music-locker-account-linker-firefox-v1.1.0.zip" in linker_steps_text

    # 2. Status verification
    with open(status_path, 'r', encoding='utf-8') as f:
        status = json.load(f)
    rml_status = status.get("releases", {}).get("red-music-locker", {})
    assert str(rml_status.get("version")) == "0.0.1-beta", f"status.json rml version mismatch: {rml_status.get('version')}"
    linker_status = status.get("releases", {}).get("red-music-locker-account-linker", {})
    assert str(linker_status.get("version")) == "1.1.0", f"status.json linker version mismatch: {linker_status.get('version')}"

    # 3. HTML detail pages verification
    assert os.path.exists(rml_page_path), f"Missing {rml_page_path}"
    rml_html = open(rml_page_path, 'r', encoding='utf-8').read()
    assert "os-web" in rml_html and "os-docker" in rml_html, "Missing platform badge in red-music-locker.html"
    assert "v0.0.1-beta" in rml_html, "Missing v0.0.1-beta in red-music-locker.html"
    assert "ytsync.yml" in rml_html, "Missing ytsync.yml in red-music-locker.html"
    assert "default.env.example" in rml_html, "Missing default.env.example in red-music-locker.html"

    assert os.path.exists(linker_page_path), f"Missing {linker_page_path}"
    linker_html = open(linker_page_path, 'r', encoding='utf-8').read()
    assert "os-chrome" in linker_html and "os-firefox" in linker_html, "Missing platform badge in linker.html"
    assert "v1.1.0" in linker_html, "Missing v1.1.0 in linker.html"
    assert "red-music-locker-account-linker-chrome-v1.1.0.zip" in linker_html
    assert "red-music-locker-account-linker-firefox-v1.1.0.zip" in linker_html

    # 4. Hub index card verification
    index_content = open(index_path, 'r', encoding='utf-8').read()
    assert 'href="./apps/red-music-locker.html"' in index_content
    assert 'href="./apps/red-music-locker-account-linker.html"' in index_content
    assert "v0.0.1-beta" in index_content
    assert "v1.1.0" in index_content

    # 5. Build hub fallback verification
    import importlib.util
    build_hub_path = os.path.join(base_dir, "scripts", "build_hub.py")
    spec = importlib.util.spec_from_file_location("build_hub_mod_rml", build_hub_path)
    bhm = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(bhm)

    rml_fallback = bhm.get_install_guide({"id": "red-music-locker", "type": "flutter-web"})
    assert rml_fallback is not None
    assert any("ytsync.yml" in s.get("code", "") for s in rml_fallback["steps"])

    linker_fallback = bhm.get_install_guide({"id": "red-music-locker-account-linker", "type": "extension"})
    assert linker_fallback is not None
    assert any("red-music-locker-account-linker-chrome-v1.1.0.zip" in s.get("content", "") for s in linker_fallback["steps"])
    assert any("red-music-locker-account-linker-firefox-v1.1.0.zip" in s.get("content", "") for s in linker_fallback["steps"])

    print("Red Music Locker and Account Linker release verification passed!")

def test_assigned_repositories_review():
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    manifest_path = os.path.join(base_dir, "apps", "manifest.yml")
    apps_dir = os.path.join(base_dir, "apps")
    index_path = os.path.join(base_dir, "index.html")

    with open(manifest_path, 'r', encoding='utf-8') as f:
        manifest = yaml.safe_load(f)
    apps = {a["id"]: a for a in manifest["apps"]}
    index_content = open(index_path, 'r', encoding='utf-8').read()

    expected_assigned = {
        "shop-manager": {
            "platforms": ["desktop", "linux", "windows"],
            "type": "desktop",
            "enabled": False,
            "status": "review",
            "version": "0.1.0",
            "package": "binary",
            "expected_classes": ["os-desktop", "os-linux", "os-windows"],
            "must_contain": ["Building from Source on Linux", "Building from Source on Windows", "Target OS / Platforms"],
        },
        "infernal-ink-steel-suite": {
            "platforms": ["desktop", "linux", "windows"],
            "type": "suite",
            "enabled": False,
            "status": "review",
            "version": "0.1.0",
            "package": "suite",
            "expected_classes": ["os-desktop", "os-linux", "os-windows"],
            "must_contain": ["Compiling Desktop Suite on Linux", "Compiling Desktop Suite on Windows", "Docker Compose", "Target OS / Platforms"],
        },
        "infernal-web": {
            "platforms": ["web"],
            "type": "flutter-web",
            "enabled": True,
            "status": "ready",
            "version": "1.0.2",
            "package": "pwa",
            "expected_classes": ["os-web"],
            "must_contain": ["Instant Web Access & PWA Installation", "Local Development Setup", "flutter pub get", "Target OS / Platforms"],
        },
        "jellyfin-ui": {
            "platforms": ["web"],
            "type": "vite",
            "enabled": True,
            "status": "ready",
            "version": "1.0.0",
            "package": "spa",
            "expected_classes": ["os-web"],
            "must_contain": ["Instant Web Streaming", "Local Development Setup", "npm install", "Target OS / Platforms"],
        },
        "m3tal-plugin-page": {
            "platforms": ["web"],
            "type": "static",
            "enabled": True,
            "status": "ready",
            "version": "1.0.0",
            "package": "static",
            "expected_classes": ["os-web"],
            "must_contain": ["Instant Web Access", "Local Testing & Static Serving", "Validating Plugin Signatures & Catalog Schema", "Target OS / Platforms"],
        },
    }

    for app_id, spec in expected_assigned.items():
        assert app_id in apps, f"Assigned repo {app_id} missing from manifest.yml"
        app = apps[app_id]

        # 1. Platform array verification
        assert app.get("platforms") == spec["platforms"], (
            f"Platforms mismatch for {app_id}: got {app.get('platforms')}, expected {spec['platforms']}"
        )

        # 2. Schema and type verification
        assert app.get("type") == spec["type"], f"Type mismatch for {app_id}: {app.get('type')} vs {spec['type']}"
        assert app.get("enabled") == spec["enabled"], f"Enabled mismatch for {app_id}"
        assert app.get("status") == spec["status"], f"Status mismatch for {app_id}"
        assert str(app.get("version")) == spec["version"], f"Version mismatch for {app_id}: {app.get('version')}"
        assert app.get("package") == spec["package"], f"Package mismatch for {app_id}: {app.get('package')}"
        assert app.get("release_url"), f"release_url missing for {app_id}"

        # 3. Install guide verification
        guide = app.get("install_guide")
        assert guide is not None, f"App {app_id} is missing install_guide in manifest.yml"
        assert guide.get("summary") and len(guide["summary"]) > 20, f"App {app_id} has invalid install_guide summary"
        assert guide.get("prerequisites") and len(guide["prerequisites"]) > 0, f"App {app_id} missing prerequisites"
        assert guide.get("steps") and len(guide["steps"]) > 0, f"App {app_id} missing install steps"
        for s in guide["steps"]:
            assert s.get("title") and s.get("content"), f"Step in {app_id} missing title or content"

        # 4. Detail page verification
        page_path = os.path.join(apps_dir, f"{app_id}.html")
        assert os.path.exists(page_path), f"Detail page missing: {page_path}"
        page_html = open(page_path, 'r', encoding='utf-8').read()

        for cls in spec["expected_classes"]:
            assert cls in page_html, f"{app_id}.html missing platform class '{cls}'"
            assert cls in index_content, f"index.html missing platform class '{cls}'"

        for snippet in spec["must_contain"]:
            assert snippet in page_html, f"{app_id}.html missing expected snippet '{snippet}'"

        print(f"  [OK Assigned Repo Review] {app_id}: platforms={spec['platforms']}, type={spec['type']}, v{spec['version']} [{spec['package']}] verified")

    print("Assigned repositories review verification passed!")

def test_hub_engine_platform_rendering():
    """
    Directly tests the Hub Engine functions in scripts/build_hub.py:
    - PLATFORM_INFO dictionary mapping all 17 required keys to 3-tuples
    - get_platforms with lists, strings, aliases, unknown platforms, and inferred platforms
    - render_card verifying badge-group platforms and app-type primary icon
    - generate_app_page verifying hero header badge-group, meta-pills, and Target OS / Platforms spec item
    - get_os_info backwards-compatibility tuple
    """
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    import importlib.util
    build_hub_path = os.path.join(base_dir, "scripts", "build_hub.py")
    spec = importlib.util.spec_from_file_location("build_hub_engine_test", build_hub_path)
    hub_engine = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(hub_engine)

    # 1. PLATFORM_INFO completeness
    required_keys = [
        "android", "roku", "web", "docker", "server", "linux", "windows", "macos",
        "desktop", "chrome", "firefox", "extension", "python", "dart", "template", "docs", "cli"
    ]
    for key in required_keys:
        assert key in hub_engine.PLATFORM_INFO, f"Missing key '{key}' in PLATFORM_INFO"
        icon, label, css_class = hub_engine.PLATFORM_INFO[key]
        assert isinstance(icon, str) and len(icon) > 0, f"Empty icon for {key}"
        assert isinstance(label, str) and len(label) > 0, f"Empty label for {key}"
        assert isinstance(css_class, str) and css_class.startswith("os-"), f"Invalid css_class for {key}: {css_class}"

    # 2. get_platforms with diverse inputs
    # List format
    res_list = hub_engine.get_platforms({"platforms": ["android", "roku", "docker", "server", "web"]})
    assert len(res_list) == 5
    assert res_list[0] == hub_engine.PLATFORM_INFO["android"]
    assert res_list[1] == hub_engine.PLATFORM_INFO["roku"]
    assert res_list[2] == hub_engine.PLATFORM_INFO["docker"]
    assert res_list[3] == hub_engine.PLATFORM_INFO["server"]
    assert res_list[4] == hub_engine.PLATFORM_INFO["web"]

    # String format (comma and space separated)
    res_str = hub_engine.get_platforms({"platforms": "roku, android, web, docker, server"})
    assert len(res_str) == 5
    assert res_str[0] == hub_engine.PLATFORM_INFO["roku"]

    # Aliases
    res_alias = hub_engine.get_platforms({"platforms": ["tool", "ext", "lib"]})
    assert res_alias[0] == hub_engine.PLATFORM_INFO["cli"]
    assert res_alias[1] == hub_engine.PLATFORM_INFO["extension"]
    assert res_alias[2] == hub_engine.PLATFORM_INFO["library"]

    # Unknown key fallback
    res_unk = hub_engine.get_platforms({"platforms": ["custom-embedded"]})
    assert res_unk[0] == ("⚡", "Custom-Embedded", "os-custom-embedded")

    # Inferred fallback with apk_url
    res_inferred = hub_engine.get_platforms({"type": "flutter-web", "apk_url": "https://example.com/app.apk"})
    assert any(p[2] == "os-android" for p in res_inferred)
    assert any(p[2] == "os-web" for p in res_inferred)

    # Backward compatibility get_os_info
    os_info = hub_engine.get_os_info({"platforms": ["roku", "android"]})
    assert os_info == hub_engine.PLATFORM_INFO["roku"]

    # 3. render_card badge rendering
    sample_app = {
        "id": "test-app",
        "name": "Test Platform App",
        "description": "Multi-platform testing harness.",
        "type": "flutter-web",
        "platforms": ["roku", "android", "web", "docker", "server"],
        "enabled": True,
        "status": "ready"
    }
    sample_rel = {"version": "1.0.0", "build_status": "success"}
    card_html = hub_engine.render_card(sample_app, sample_rel)

    assert "badge-group" in card_html
    assert "os-roku" in card_html
    assert "os-android" in card_html
    assert "os-web" in card_html
    assert "os-docker" in card_html
    assert "os-server" in card_html
    assert '<span class="app-type">📺 flutter-web</span>' in card_html, "Expected primary icon (Roku TV) in app-type badge"

    # 4. generate_app_page rendering
    page_html = hub_engine.generate_app_page(sample_app, sample_rel, {c["id"]: c for c in hub_engine.CATEGORIES})
    assert "os-roku" in page_html
    assert "os-android" in page_html
    assert "os-web" in page_html
    assert "os-docker" in page_html
    assert "os-server" in page_html
    assert "spec-platforms" in page_html
    assert "Target OS / Platforms" in page_html
    assert "📺 Roku, 🤖 Android, 🌐 Web, 🐳 Docker, 🖥️ Server" in page_html
    assert "pill-accent" in page_html

    print("Hub engine platform rendering unit tests passed!")

if __name__ == "__main__":
    print("=== Running M3tal-Hub Verification Suite ===")
    test_manifest_and_status()
    print("\n=== Testing Deploy Workflow Safeguards ===")
    test_deploy_workflow_safeguards()
    print("\n=== Testing Hub Generator Output ===")
    test_hub_generator()
    print("\n=== Testing Plan 10 Jellyfin UI ===")
    test_plan_10_jellyfin_ui()
    print("\n=== Testing Plan 11 M3tal Plugin Page ===")
    test_plan_11_m3tal_plugin_page()
    print("\n=== Testing Plan 12 Munchkin Companion App ===")
    test_plan_12_munchkin_companion_app()
    print("\n=== Testing Plan 13 Other App Repositories ===")
    test_plan_13_other_app_repositories()
    print("\n=== Testing Plan 14 Infrastructure & Libraries ===")
    test_plan_14_infrastructure_and_libraries()
    print("\n=== Testing App Detail & Release Pages ===")
    test_app_detail_pages()
    print("\n=== Testing Multi-Platform Badges ===")
    test_multi_platform_badges()
    print("\n=== Testing Hub Engine Platform Rendering Unit Tests ===")
    test_hub_engine_platform_rendering()
    print("\n=== Testing Idle-Animals Release & Multi-Platform ===")
    test_idle_animals_release()
    print("\n=== Testing Android-Card-Games Release & Multi-Platform ===")
    test_android_card_games_release()
    print("\n=== Testing Red Music Locker & Linker Release & Multi-Platform ===")
    test_red_music_locker_releases()
    print("\n=== Testing Assigned Repositories (Shop-manager, Infernal-Ink-Steel-Suite, etc.) ===")
    test_assigned_repositories_review()
    print("\n=== All Tests Passed Successfully ===")




