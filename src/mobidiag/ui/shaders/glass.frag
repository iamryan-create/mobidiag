#version 440
// A slab of glass with rounded edges: it bends what lies behind near its rim, splits the colours a
// little there, blurs by "frost" and catches light on two opposite corners.
layout(location = 0) in vec2 qt_TexCoord0;
layout(location = 0) out vec4 fragColor;

layout(std140, binding = 0) uniform buf {
    mat4 qt_Matrix;
    float qt_Opacity;
    float radius;      // corner radius, in item pixels
    float bezel;       // width of the curved rim
    float strength;    // how far the rim bends, in pixels
    float dispersion;  // difference between red and blue
    float frost;       // blur radius, in pixels
    float lod;         // mip level read for the blur
    float shine;       // brightness of the edge light
    vec2 size;         // size of the item
    vec2 origin;       // position of the item in the source
    vec2 extent;       // size of the source
    vec4 tint;         // laid over the result; Qt hands colours over premultiplied
};
layout(binding = 1) uniform sampler2D source;

float roundedBox(vec2 p, vec2 b, float r) {
    vec2 q = abs(p) - b + r;
    return min(max(q.x, q.y), 0.0) + length(max(q, 0.0)) - r;
}

vec3 behind(vec2 position) {
    // Points of a sunflower spread, read from a smaller mip: an even blur in few samples.
    if (frost < 0.5)
        return textureLod(source, clamp(position / extent, 0.0, 1.0), 0.0).rgb;
    vec3 sum = vec3(0.0);
    for (int i = 0; i < 12; ++i) {
        float distance = sqrt((float(i) + 0.5) / 12.0) * frost;
        float angle = float(i) * 2.39996;
        vec2 at = position + distance * vec2(cos(angle), sin(angle));
        sum += textureLod(source, clamp(at / extent, 0.001, 0.999), lod).rgb;
    }
    return sum / 12.0;
}

void main() {
    vec2 pixel = qt_TexCoord0 * size;
    vec2 p = pixel - size * 0.5;
    float r = min(radius, min(size.x, size.y) * 0.5);
    float d = roundedBox(p, size * 0.5, r);
    float cover = clamp(0.5 - d, 0.0, 1.0);
    if (cover <= 0.0) {
        fragColor = vec4(0.0);
        return;
    }
    // Outward direction of the nearest edge.
    vec2 e = vec2(0.75, 0.0);
    vec2 normal = vec2(roundedBox(p + e.xy, size * 0.5, r) - roundedBox(p - e.xy, size * 0.5, r),
                       roundedBox(p + e.yx, size * 0.5, r) - roundedBox(p - e.yx, size * 0.5, r));
    normal = length(normal) > 0.0001 ? normalize(normal) : vec2(0.0);

    // The rim is a quarter circle in section: flat inside, steep at the very edge.
    float t = clamp(1.0 + d / max(bezel, 1.0), 0.0, 1.0);
    float bend = strength * (1.0 - sqrt(max(1.0 - t * t, 0.0)));
    vec2 at = origin + pixel;
    vec3 color;
    if (t > 0.0 && dispersion > 0.0) {
        color.r = behind(at - normal * bend * (1.0 - dispersion)).r;
        color.g = behind(at - normal * bend).g;
        color.b = behind(at - normal * bend * (1.0 + dispersion)).b;
    } else {
        color = behind(at);
    }

    color = color * (1.0 - tint.a) + tint.rgb;
    // Soft light from above, then the bright line along the edge.
    color += shine * 0.05 * (1.0 - smoothstep(0.0, 0.55, qt_TexCoord0.y));
    float facing = dot(normal, normalize(vec2(-0.55, -0.83)));
    float line = smoothstep(-2.2, -0.8, d) * (1.0 - smoothstep(-0.4, 0.4, d));
    color += line * shine * (0.05 + 0.75 * pow(abs(facing), 6.0) + 0.10 * max(facing, 0.0));
    color += shine * 0.07 * t * t * max(facing, 0.0);
    color -= 0.06 * t * t * max(-facing, 0.0);
    fragColor = vec4(clamp(color, 0.0, 1.0), 1.0) * cover * qt_Opacity;
}
