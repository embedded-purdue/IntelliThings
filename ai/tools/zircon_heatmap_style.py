"""Guarded Zircon 3.0.0 renderer patches: heatmap transparency and viewer idle camera bridge."""

import hashlib
import re
import subprocess


def install_heatmap_opacity(page, html, backup):
    # Keep vendor files intact; the page loads a derived copy with a cache-busting name.
    pattern = r'src="(bundle\.[^"/]+\.js|demo-heatmap-[^"/]+\.js)"'
    for filename in re.findall(pattern, html):
        source_name = filename
        if filename.startswith("demo-heatmap-"):
            source_name = (
                "bundle."
                + filename.split("demo-heatmap-", 1)[1].split("-opacity-", 1)[0]
                + ".js"
            )
        source = subprocess.check_output(
            [
                "docker",
                "exec",
                "zircon-proxy",
                "cat",
                f"/app/pages/{page}/{source_name}",
            ]
        ).decode()
        # Both shader-material constructors in the shared heatmap component.
        shader = "AP" if page == "viewer" else "zP"
        material = f'fragmentShader:{shader},side:2,glslVersion:"300 es",depthTest:!0,depthWrite:!0'
        if material not in source:
            continue
        if source.count(material) != (2 if page == "viewer" else 1):
            raise RuntimeError(
                "Zircon heatmap bundle changed; review transparency patch before installing"
            )
        patched = source.replace(
            material,
            f'fragmentShader:{shader},side:2,glslVersion:"300 es",transparent:!0,depthTest:!0,depthWrite:!1',
        )
        start = patched.index(shader + '="')
        end = (
            patched.index(";", patched.index("fragColor = vec4(color, 1.0);", start))
            + 1
        )
        segment = patched[start:end]
        if "uniform sampler2D uDataTexture" not in segment:
            raise RuntimeError("Unexpected heatmap shader")
        patched = (
            patched[:start]
            + segment.replace(
                "fragColor = vec4(color, 1.0);", "fragColor = vec4(color, 0.25);"
            )
            + patched[end:]
        )
        if page == "viewer":
            # Preserve native Auto Rotate; add the idle step only while it is off.
            hook = "const e=Tl(),t=yd(e=>e.stage.autoRotateSpeed);"
            if patched.count(hook) != 1:
                raise RuntimeError(
                    "Zircon camera hook changed; review idle orbit bridge"
                )
            bridge = (
                "(0,c.useEffect)(()=>{window.intellithingsInvalidate=()=>e.invalidate?.();"
                "if(t===0){let frame;const tick=()=>{"
                "const step=window.intellithingsIdleOrbit?.step();"
                "if(Number.isFinite(step)&&Math.abs(step)<=1&&step!==0)"
                "e.state.update(state=>{e.rotate(state,step,0)});frame=requestAnimationFrame(tick)};"
                "frame=requestAnimationFrame(tick);return()=>cancelAnimationFrame(frame)}},[t,e]);"
            )
            patched = patched.replace(hook, hook + bridge)
            # Expose only the existing spotlight action attributes on native rows.
            # This reuses Zircon's authenticated state subscription, with no new API.
            row = 'function YS(e){const{uid:t,compact:n,className:r}=e,s=In(e=>e.theme.colors),o=hu(t);'
            if patched.count(row) != 1:
                raise RuntimeError("Zircon sensor row hook changed; review action attributes")
            patched = patched.replace(row, row[:-1] + ',itState=uu(t);')
            row_props = 'className:r,css:[sn,{alignItems:"stretch",gap:"1px"}]'
            if patched.count(row_props) != 1:
                raise RuntimeError("Zircon sensor row markup changed; review action attributes")
            patched = patched.replace(row_props,
                '"data-it-actions":t.startsWith("sensor.intellithings_spotlight_")?JSON.stringify(itState?.attrs?.actions??[]):void 0,' + row_props)
            uniforms = "const i=e.uniforms[n];i&&(i.value=t.value)"
            if patched.count(uniforms) != 1:
                raise RuntimeError("Zircon heatmap uniform hook changed; review transition patch")
            patched = patched.replace(uniforms,
                'const i=e.uniforms[n];i&&(n==="uDataTexture"&&window.intellithingsHeatmapTransition?.(i.value,t.value),i.value=t.value)')
        saved = backup / f"{page}-{source_name}"
        if not saved.exists():
            saved.write_text(source)
        target = (
            "demo-heatmap-"
            + source_name[len("bundle.") : -3]
            + "-opacity-25-" + hashlib.sha256(patched.encode()).hexdigest()[:12] + ".js"
        )
        subprocess.run(
            [
                "docker",
                "exec",
                "-i",
                "zircon-proxy",
                "sh",
                "-c",
                f"cat > /app/pages/{page}/{target}",
            ],
            input=patched,
            text=True,
            check=True,
        )
        return html.replace(f'src="{filename}"', f'src="{target}"')
    raise RuntimeError(
        f"No supported heatmap renderer in {page}; no opacity changes made"
    )
