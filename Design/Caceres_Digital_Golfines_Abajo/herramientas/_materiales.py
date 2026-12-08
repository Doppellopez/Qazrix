"""Material con textura en proyeccion de caja (como en ts01)."""
import bpy

TEX = None


def material(nombre, archivo=None, tinte=(1, 1, 1), escala=3.0, rgb=(0.5, 0.5, 0.5), rug=0.9):
    m = bpy.data.materials.new(nombre)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    bsdf.inputs["Roughness"].default_value = rug
    if not archivo:
        bsdf.inputs["Base Color"].default_value = (*rgb, 1)
        return m
    coord = nt.nodes.new("ShaderNodeTexCoord")
    mapa = nt.nodes.new("ShaderNodeMapping")
    mapa.inputs["Scale"].default_value = (1 / escala,) * 3
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(str(TEX / archivo))
    tex.projection, tex.projection_blend = "BOX", 0.15
    mult = nt.nodes.new("ShaderNodeVectorMath")
    mult.operation = "MULTIPLY"
    mult.inputs[1].default_value = tinte
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.8
    bump.inputs["Distance"].default_value = 0.04
    nt.links.new(coord.outputs["Object"], mapa.inputs["Vector"])
    nt.links.new(mapa.outputs["Vector"], tex.inputs["Vector"])
    nt.links.new(tex.outputs["Color"], mult.inputs[0])
    nt.links.new(mult.outputs["Vector"], bsdf.inputs["Base Color"])
    nt.links.new(tex.outputs["Color"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return m


