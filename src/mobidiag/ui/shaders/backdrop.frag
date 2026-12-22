#version 440
// What lies behind the glass. Three pictures, chosen in the settings: soft clouds of colour, spheres lit
// from the top left, or overlapping waves.
layout(location = 0) in vec2 qt_TexCoord0;
layout(location = 0) out vec4 fragColor;

layout(std140, binding = 0) uniform buf {
    mat4 qt_Matrix;
    float qt_Opacity;
    float phase;    // moves the picture a little when the page changes
    float aspect;
    float kind;     // 0 soft, 1 spheres, 2 waves
    float light;    // 1 on the light theme
    vec4 ground;
    vec4 first;
    vec4 second;
    vec4 third;
};

float hash(vec2 p) {
    return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453);
}

// --- spheres ---

vec3 sphere(vec3 below, vec2 p, vec2 center, float radius, vec3 color) {
    vec2 n = (p - center) / radius;
    float reach = length(n);
    float edge = 0.0016 / radius;
    // Its shadow, thrown down and to the right.
    float away = length(n - vec2(0.10, 0.16));
    below *= 1.0 - mix(0.45, 0.10, light) * smoothstep(1.35, 0.85, away);
    if (reach > 1.0 + edge)
        return below;
    float z = sqrt(max(1.0 - reach * reach, 0.0));
    float lit = dot(vec3(n, z), normalize(vec3(-0.55, -0.72, 0.42)));
    float body = smoothstep(-0.55, 1.0, lit);
    vec3 dark = mix(color * 0.10, color * 0.97, light);
    vec3 bright = mix(color * 0.95, mix(color, vec3(1.0), 0.62), light);
    vec3 result = mix(dark, bright, body * body);
    // Light that comes round the far edge.
    result += color * mix(0.55, 0.0, light) * pow(1.0 - z, 4.0) * smoothstep(0.2, -0.8, lit);
    result += mix(0.02, 0.20, light) * pow(max(lit, 0.0), 14.0);
    return mix(below, result, smoothstep(1.0 + edge, 1.0 - edge, reach));
}

vec3 spheres(vec2 p) {
    vec3 color = ground.rgb * mix(1.5 - 1.0 * length(p - vec2(-0.3 * aspect, 0.0)), 1.0, light);
    vec2 drift = 0.05 * vec2(sin(phase), cos(phase * 0.8));
    color = sphere(color, p, vec2(0.36 * aspect, 0.05) - drift * 0.6, 0.17, third.rgb);
    color = sphere(color, p, vec2(-0.47 * aspect, 0.40) + drift, 0.34, second.rgb);
    color = sphere(color, p, vec2(0.26 * aspect, 1.12) + drift * vec2(1.4, 0.7), 0.66, first.rgb);
    return color;
}

// --- clouds ---

float cloud(vec2 p, vec2 center, vec2 size) {
    vec2 d = (p - center) / size;
    return exp(-dot(d, d));
}

vec3 clouds(vec2 p) {
    vec2 q = p + 0.11 * vec2(sin(p.y * 3.4 + phase), cos(p.x * 2.6 - phase * 0.8));
    q += 0.05 * vec2(sin(q.y * 7.1 - phase * 1.3), cos(q.x * 5.7 + phase));
    vec3 color = ground.rgb;
    color = mix(color, first.rgb, 0.95 * cloud(q, vec2(-0.34 * aspect, 0.12), vec2(0.62, 0.42)));
    color = mix(color, second.rgb, 0.95 * cloud(q, vec2(0.40 * aspect, 0.36), vec2(0.60, 0.40)));
    color = mix(color, third.rgb, 0.90 * cloud(q, vec2(-0.10 * aspect, 1.02), vec2(0.80, 0.36)));
    color = mix(color, first.rgb, 0.60 * cloud(q, vec2(0.46 * aspect, 1.05), vec2(0.40, 0.30)));
    // A brighter fold where two of them meet.
    float fold = q.y - 0.62 + 0.22 * sin(q.x * 1.7 + phase * 0.6) - 0.20 * q.x;
    color *= 1.0 + mix(0.32, 0.03, light) * exp(-fold * fold * 60.0) * smoothstep(-0.9, 0.4, q.x);
    return color;
}

// --- sheets ---

vec3 sheet(vec3 below, vec4 color, float y, float soft) {
    float depth = mix(0.70, 0.93, light);
    float glow = mix(0.75, 0.06, light);
    float inside = smoothstep(-soft, soft, y);
    vec3 lit = mix(color.rgb * depth, color.rgb + glow * color.rgb, exp(-max(y, 0.0) * 5.5));
    float shadow = exp(-max(-y, 0.0) * 9.0) * 0.5 * (1.0 - depth) * (1.0 - inside);
    return mix(below * (1.0 - shadow), lit, inside * color.a);
}

vec3 sheets(vec2 p) {
    float x = p.x;
    vec3 color = ground.rgb * mix(1.1 - 0.3 * length(qt_TexCoord0 - vec2(0.25, 0.1)), 1.0, light);
    float a = p.y - 0.30 + 0.17 * sin(x * 1.9 + phase) + 0.05 * sin(x * 4.3 - phase * 1.4) - 0.16 * x;
    float b = p.y - 0.58 + 0.15 * sin(x * 1.6 + 1.7 + phase * 0.8) + 0.05 * sin(x * 3.7 + phase) + 0.10 * x;
    float c = p.y - 0.86 + 0.13 * sin(x * 2.0 + 3.6 + phase * 1.2) - 0.08 * x;
    color = sheet(color, first, a, 0.006);
    color = sheet(color, second, b, 0.005);
    return sheet(color, third, c, 0.004);
}

void main() {
    vec2 p = vec2((qt_TexCoord0.x - 0.5) * aspect, qt_TexCoord0.y);
    vec3 color = kind < 0.5 ? clouds(p) : kind < 1.5 ? spheres(p) : sheets(p);
    color += (hash(gl_FragCoord.xy) - 0.5) / 128.0; // hides the steps of slow gradients
    fragColor = vec4(color, 1.0) * qt_Opacity;
}
