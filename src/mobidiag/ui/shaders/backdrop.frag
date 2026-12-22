#version 440
// Overlapping sheets lit along their upper edge. The same motif is drawn on the phone's screen.
layout(location = 0) in vec2 qt_TexCoord0;
layout(location = 0) out vec4 fragColor;

layout(std140, binding = 0) uniform buf {
    mat4 qt_Matrix;
    float qt_Opacity;
    float phase;
    float aspect;
    float glow;     // how much brighter the lit edge is
    float depth;    // how dark a sheet gets away from it
    vec4 ground;
    vec4 first;
    vec4 second;
    vec4 third;
};

float hash(vec2 p) {
    return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453);
}

vec3 sheet(vec3 below, vec4 color, float y, float soft) {
    float inside = smoothstep(-soft, soft, y);
    float light = exp(-max(y, 0.0) * 5.5);
    vec3 lit = mix(color.rgb * depth, color.rgb + glow * color.rgb, light);
    float shadow = exp(-max(-y, 0.0) * 9.0) * 0.5 * (1.0 - depth) * (1.0 - inside);
    return mix(below * (1.0 - shadow), lit, inside * color.a);
}

void main() {
    vec2 p = vec2((qt_TexCoord0.x - 0.5) * aspect, qt_TexCoord0.y);
    float x = p.x;
    vec3 color = ground.rgb * (1.0 + 0.4 * (1.0 - depth) - 1.05 * (1.0 - depth) * length(qt_TexCoord0 - vec2(0.25, 0.1)));
    float a = p.y - 0.30 + 0.17 * sin(x * 1.9 + phase) + 0.05 * sin(x * 4.3 - phase * 1.4) - 0.16 * x;
    float b = p.y - 0.58 + 0.15 * sin(x * 1.6 + 1.7 + phase * 0.8) + 0.05 * sin(x * 3.7 + phase) + 0.10 * x;
    float c = p.y - 0.86 + 0.13 * sin(x * 2.0 + 3.6 + phase * 1.2) - 0.08 * x;
    color = sheet(color, first, a, 0.006);
    color = sheet(color, second, b, 0.005);
    color = sheet(color, third, c, 0.004);
    color += (hash(gl_FragCoord.xy) - 0.5) / 255.0; // hides the steps of slow gradients
    fragColor = vec4(color, 1.0) * qt_Opacity;
}
