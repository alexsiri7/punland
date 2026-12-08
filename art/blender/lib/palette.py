"""One material per part, in its base tone only (asset contract, "Materials").

No textures, metallic 0, roughness 1: the renderer's two-step toon ramp makes the shade tone.
"""

import bpy


def linear(hex_colour: str) -> tuple[float, float, float, float]:
    """An sRGB `#RRGGBB` as linear RGBA, as Blender's colours and glTF's baseColorFactor hold it."""

    def channel(c: float) -> float:
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    rgb = [int(hex_colour[i : i + 2], 16) / 255 for i in (1, 3, 5)]
    return (*(channel(c) for c in rgb), 1.0)


def material(name: str, hex_colour: str, alpha: float = 1.0) -> bpy.types.Material:
    """The part's material, named after it, with `hex_colour` as its base colour.
    Set `alpha < 1.0` for transparent glass/glow materials (glTF `alphaMode: BLEND`)."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = next(node for node in mat.node_tree.nodes if node.type == "BSDF_PRINCIPLED")
    r, g, b, _ = linear(hex_colour)
    bsdf.inputs["Base Color"].default_value = (r, g, b, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.0
    bsdf.inputs["Roughness"].default_value = 1.0
    if alpha < 1.0:
        bsdf.inputs["Alpha"].default_value = alpha
        if hasattr(mat, "blend_method"):
            mat.blend_method = "BLEND"
        if hasattr(mat, "surface_render_method"):
            mat.surface_render_method = "BLENDED"
    mat.diffuse_color = (r, g, b, alpha)
    return mat
