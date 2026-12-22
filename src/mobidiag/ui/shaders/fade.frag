#version 440
// The top of the backdrop again, laid over the page: what scrolls up dissolves before it reaches
// the edge of the window.
layout(location = 0) in vec2 qt_TexCoord0;
layout(location = 0) out vec4 fragColor;

layout(std140, binding = 0) uniform buf {
    mat4 qt_Matrix;
    float qt_Opacity;
    float solid;   // share of the height that hides everything
    vec2 origin;
    vec2 size;
    vec2 extent;
};
layout(binding = 1) uniform sampler2D source;

void main() {
    float cover = 1.0 - smoothstep(solid, 1.0, qt_TexCoord0.y);
    fragColor = vec4(texture(source, (origin + qt_TexCoord0 * size) / extent).rgb, 1.0) * cover * qt_Opacity;
}
