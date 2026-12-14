#!/bin/bash
# Run as a local desktop user. Keep the profile and the test page ephemeral.
set -eu
test "$EUID" -ne 0
root=$(mktemp -d "${XDG_RUNTIME_DIR:?}/dds-webgl.XXXXXXXX")
mkdir "$root/profile"
cat >"$root/profile/user.js" <<'PREF'
user_pref("browser.shell.checkDefaultBrowser",false);
user_pref("browser.aboutwelcome.enabled",false);
user_pref("browser.startup.homepage_override.mstone","ignore");
user_pref("browser.startup.page",0);
user_pref("browser.tabs.warnOnClose",false);
user_pref("datareporting.policy.dataSubmissionEnabled",false);
user_pref("network.captive-portal-service.enabled",false);
user_pref("network.connectivity-service.enabled",false);
PREF
cat >"$root/test.html" <<'HTML'
<!doctype html><meta charset=utf-8><title>DDS GPU TEST</title>
<style>body{background:#152535;color:white;font:24px sans-serif;text-align:center}canvas{width:300px;height:160px}</style>
<h2>RG DDS · WebGL 2</h2><canvas width=64 height=64></canvas><p></p>
<script>
function done(result){document.title='DDSGL '+result;document.querySelector('p').textContent=result}
try {
const gl=document.querySelector('canvas').getContext('webgl2',{antialias:false});
if(!gl) throw Error('no WebGL2 context');
const ext=gl.getExtension('WEBGL_debug_renderer_info');
const gpu=gl.getParameter(ext?ext.UNMASKED_RENDERER_WEBGL:gl.RENDERER);
const prog=gl.createProgram();
for(const [kind,code] of [[gl.VERTEX_SHADER,'void main(){gl_Position=vec4(vec2((gl_VertexID<<1)&2,gl_VertexID&2)*2.-1.,0.,1.);}'],[gl.FRAGMENT_SHADER,'precision highp float;out vec4 color;void main(){color=vec4(0.25,0.75,0.5,1.);}']]){
 const shader=gl.createShader(kind);
 gl.shaderSource(shader,'#version 300 es\n'+code);
 gl.compileShader(shader);
 if(!gl.getShaderParameter(shader,gl.COMPILE_STATUS))throw Error(gl.getShaderInfoLog(shader));
 gl.attachShader(prog,shader);
}
gl.linkProgram(prog);
if(!gl.getProgramParameter(prog,gl.LINK_STATUS))throw Error('link');
gl.useProgram(prog);gl.drawArrays(gl.TRIANGLES,0,3);
const p=new Uint8Array(4);
gl.readPixels(32,32,1,1,gl.RGBA,gl.UNSIGNED_BYTE,p);
if(gl.getError()||[64,191,128,255].some((v,i)=>Math.abs(v-p[i])>1))throw Error('pixel '+p);
done('PASS '+p+' '+gpu);
}catch(e){done('FAIL '+e.message)}
</script>
HTML
firefox-esr --offline --no-remote --new-instance --profile "$root/profile" "file://$root/test.html" >"$root/log" 2>&1 &
pid=$!
cleanup() {
    kill -TERM "$pid" 2>/dev/null || true
    wait "$pid" || true
    tail -12 "$root/log"|cut -c1-175
    rm -rf "$root"
}
trap cleanup EXIT
for i in {1..60}; do
    kill -0 "$pid" 2>/dev/null || break
    if title=$(xdotool search --onlyvisible --pid "$pid" --all --name '^DDSGL ' getwindowname 2>/dev/null); then
        echo "$title"
        [[ $title == 'DDSGL PASS '* ]] && exit 0
        exit 1
    fi
    sleep .3
done
exit 2
