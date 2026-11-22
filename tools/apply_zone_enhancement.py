"""Run with UE's Python commandlet after preparing the enhancement masks.

Creates DAoC-owned materials, configures and saves CamelotHills. Pack assets
are referenced without changing their materials or mesh geometry.
"""
import json
import sys
from pathlib import Path
import unreal as ue
sys.path.insert(0, str(Path(__file__).parent))
from prepare_grass_culling import prepare_grass

ROOT = Path(r"D:\CamelotCore\tests\build")
ASSETS = "/Game/DAoC/Enhanced"
tools = ue.AssetToolsHelpers.get_asset_tools()
mel = ue.MaterialEditingLibrary


def load(path, kind=None):
    asset = ue.load_asset(path)
    if asset is None or (kind and not isinstance(asset, kind)):
        raise RuntimeError("Missing or incompatible asset: " + path)
    return asset


def create(name, cls, factory):
    existing = ue.load_asset(ASSETS + "/" + name)
    return existing or tools.create_asset(name, ASSETS, cls, factory)


def save(asset):
    if not ue.get_editor_subsystem(ue.EditorAssetSubsystem).save_loaded_asset(asset, only_if_is_dirty=False):
        raise RuntimeError("Failed to save " + asset.get_path_name())


def import_mask(zone):
    task = ue.AssetImportTask()
    task.filename = str(ROOT / ("enhancement" + zone) / "terrain-weights.png")
    task.destination_path = ASSETS
    task.destination_name = "T_GroundWeights_" + zone
    task.automated = True
    task.replace_existing = True
    task.save = False
    tools.import_asset_tasks([task])
    tex = load(ASSETS + "/" + task.destination_name, ue.Texture2D)
    tex.set_editor_property("srgb", False)
    tex.set_editor_property("compression_settings", ue.TextureCompressionSettings.TC_MASKS)
    tex.set_editor_property("address_x", ue.TextureAddress.TA_CLAMP)
    tex.set_editor_property("address_y", ue.TextureAddress.TA_CLAMP)
    save(tex)
    return tex


def build_material(default_mask):
    material = create("M_DaocEnhancedGround", ue.Material, ue.MaterialFactoryNew())
    mel.delete_all_material_expressions(material)
    material.set_editor_property("two_sided", False)
    material.set_editor_property("blend_mode", ue.BlendMode.BLEND_OPAQUE)
    expressions = []

    def node(cls, **properties):
        expression = mel.create_material_expression(material, cls, -1200+(len(expressions)%6)*180, (len(expressions)//6)*160)
        for key,value in properties.items(): expression.set_editor_property(key,value)
        expressions.append(expression)
        return expression

    def link(source, target, pin, output=""):
        if not mel.connect_material_expressions(source, output, target, pin):
            raise RuntimeError("Material connection failed: " + pin)

    def binary(cls, a, b):
        result = node(cls); link(a,result,"A"); link(b,result,"B"); return result

    def scalar(value): return node(ue.MaterialExpressionConstant,r=value)

    def sample(texture, uv, normal=False, parameter=None, linear=False):
        cls = ue.MaterialExpressionTextureSampleParameter2D if parameter else ue.MaterialExpressionTextureSample
        result = node(cls, texture=texture, sampler_type=(ue.MaterialSamplerType.SAMPLERTYPE_NORMAL if normal else
            ue.MaterialSamplerType.SAMPLERTYPE_MASKS if linear else ue.MaterialSamplerType.SAMPLERTYPE_COLOR))
        if parameter: result.set_editor_property("parameter_name",parameter)
        link(uv,result,"")
        return result

    zone_uv = node(ue.MaterialExpressionTextureCoordinate)
    world = node(ue.MaterialExpressionWorldPosition)
    xy = node(ue.MaterialExpressionComponentMask,r=True,g=True,b=False,a=False); link(world,xy,"")
    tiling = node(ue.MaterialExpressionScalarParameter,parameter_name="GroundUVScale",default_value=.0025)
    uv = binary(ue.MaterialExpressionMultiply, xy, tiling)
    weights = sample(default_mask,zone_uv,parameter="GroundWeights",linear=True)
    channels = []
    for channel in ("R","G","B","A"):
        value = node(ue.MaterialExpressionComponentMask,r=channel=="R",g=channel=="G",b=channel=="B",a=channel=="A")
        link(weights,value,"","RGBA"); channels.append(value)
    # Normalize quantized weights to avoid dark seams where their sum rounds down.
    total = binary(ue.MaterialExpressionAdd,binary(ue.MaterialExpressionAdd,channels[0],channels[1]),
        binary(ue.MaterialExpressionAdd,channels[2],channels[3]))
    total = binary(ue.MaterialExpressionMax,total,scalar(.001))
    channels = [binary(ue.MaterialExpressionDivide,c,total) for c in channels]
    grass = sample(load("/Game/GrassLandscape/Textures/4k/gl1_ground_IV_albedo"),uv)
    soil = sample(load("/Game/PN_FoliageCollection/Textures/LandscapeTextures/ground_II_albedo"),uv)
    original = sample(load("/Game/DAoC/ZoneTextures/T_DaocTerrain_FE5686EB"),zone_uv,parameter="ZoneDiffuse")
    rock = binary(ue.MaterialExpressionMultiply,soil,scalar(.72))
    colors = [grass,soil,rock,original]
    result = binary(ue.MaterialExpressionMultiply,colors[0],channels[0])
    for color,weight in zip(colors[1:],channels[1:]):
        result = binary(ue.MaterialExpressionAdd,result,binary(ue.MaterialExpressionMultiply,color,weight))
    # Small contribution from the zone atlas retains DAoC's broad regional color.
    tint = node(ue.MaterialExpressionLinearInterpolate)
    link(result,tint,"A"); link(original,tint,"B"); link(scalar(.08),tint,"Alpha")
    mel.connect_material_property(tint,"",ue.MaterialProperty.MP_BASE_COLOR)
    grass_n = sample(load("/Game/GrassLandscape/Textures/4k/gl1_ground_IV_normal"),uv,normal=True)
    soil_n = sample(load("/Game/PN_FoliageCollection/Textures/LandscapeTextures/ground_II_normal"),uv,normal=True)
    flat_n = node(ue.MaterialExpressionConstant3Vector,constant=ue.LinearColor(0,0,1,1))
    normal = binary(ue.MaterialExpressionAdd,binary(ue.MaterialExpressionMultiply,grass_n,channels[0]),
        binary(ue.MaterialExpressionMultiply,soil_n,binary(ue.MaterialExpressionAdd,channels[1],channels[2])))
    normal = binary(ue.MaterialExpressionAdd,normal,binary(ue.MaterialExpressionMultiply,flat_n,channels[3]))
    normalized = node(ue.MaterialExpressionNormalize); link(normal,normalized,"")
    mel.connect_material_property(normalized,"",ue.MaterialProperty.MP_NORMAL)
    mel.connect_material_property(scalar(.9),"",ue.MaterialProperty.MP_ROUGHNESS)
    mel.connect_material_property(scalar(.2),"",ue.MaterialProperty.MP_SPECULAR)
    mel.recompile_material(material)
    save(material)
    return material


def configure(actor, zone, material):
    info = json.loads((ROOT/("enhancement"+zone)/"ground-cover.json").read_text())
    if not actor.set_ground_cover_mask(info["width"],info["samples"],info["zone"]):
        raise RuntimeError("Ground-cover mask rejected")
    actor.set_editor_property("enhanced_terrain_material",material)
    actor.set_editor_property("ground_cover_meshes",prepare_grass())
    replacements = []
    for name,variant in [("elm1.nif","Field_02"),("elm2.nif","Field_01"),("oak1.nif","Field_05"),("bwillow.nif","Field_03"),("bpinea.nif","Field_04")]:
        replacement = ue.DaocSceneryReplacement()
        replacement.set_editor_property("nif_name",Path(name).stem)
        replacement.set_editor_property("mesh",load("/Game/BlackAlder/Geometry/SimpleWind/SM_BlackAlder_"+variant,ue.StaticMesh))
        replacement.set_editor_property("height_multiplier",.78)
        replacement.set_editor_property("width_multiplier",1.0)
        replacements.append(replacement)
    actor.set_editor_property("scenery_replacements",replacements)
    actor.set_editor_property("enable_enhancement",True)
    actor.set_editor_property("ground_cover_spacing",90.0)
    actor.set_editor_property("ground_cover_cull_distance",2500.0)
    actor.rebuild_zone()


masks = {zone:import_mask(zone) for zone in ("000","001")}
parent = build_material(masks["000"])
instances = {}
for zone in masks:
    instance = create("MI_DaocEnhancedGround_"+zone,ue.MaterialInstanceConstant,ue.MaterialInstanceConstantFactoryNew())
    mel.set_material_instance_parent(instance,parent)
    mel.set_material_instance_texture_parameter_value(instance,"GroundWeights",masks[zone])
    atlas = load("/Game/DAoC/ZoneTextures/T_DaocTerrain_"+("FE5686EB" if zone=="000" else "46EAE18E"))
    mel.set_material_instance_texture_parameter_value(instance,"ZoneDiffuse",atlas)
    mel.update_material_instance(instance)
    save(instance)
    instances[zone] = instance

levels = ue.get_editor_subsystem(ue.LevelEditorSubsystem)
if not levels.load_level("/Game/CamelotHills"):
    raise RuntimeError("Cannot load CamelotHills")
actors = ue.get_editor_subsystem(ue.EditorActorSubsystem)
zone_actors = [a for a in actors.get_all_level_actors() if isinstance(a,ue.DaocZoneActor)]
if not zone_actors: raise RuntimeError("No DAoC zone actor in CamelotHills")
report = []
for actor in zone_actors:
    path = actor.get_editor_property("zone_export_directory")
    # The existing level loads its zone from Level Blueprint during play,
    # leaving the editor actor empty. Populate it for editor preview and cooking.
    if not path:
        path = r"D:\extract173\zones\zone000"
    if not actor.load_zone_export_from_directory(path):
        raise RuntimeError("Cannot load actor zone: " + path)
    zone = Path(path).name.replace("zone","")
    if zone not in instances: raise RuntimeError("Unsupported zone on actor: " + path)
    before = actor.get_editor_property("visible_fixture_count")
    configure(actor,zone,instances[zone])
    cover = actor.get_editor_property("ground_cover_instance_count")
    if cover < 1000 or actor.get_editor_property("visible_fixture_count") != before:
        raise RuntimeError("Enhancement fixture/ground-cover verification failed")
    actor.rebuild_zone()
    if actor.get_editor_property("ground_cover_instance_count") != cover:
        raise RuntimeError("Ground cover is not deterministic")
    actor.set_editor_property("enable_enhancement",False)
    actor.rebuild_zone()
    if actor.get_editor_property("ground_cover_instance_count") != 0 or actor.get_editor_property("visible_fixture_count") != before:
        raise RuntimeError("Enhancement rollback verification failed")
    actor.set_editor_property("enable_enhancement",True)
    actor.rebuild_zone()
    modern_trees = sum(component.get_instance_count() for component in actor.get_components_by_class(ue.InstancedStaticMeshComponent)
        if component.get_editor_property("static_mesh") and component.get_editor_property("static_mesh").get_path_name().startswith("/Game/BlackAlder/"))
    if modern_trees == 0: raise RuntimeError("No modern tree replacements were created")
    report.append({"actor":actor.get_actor_label(),"zone":zone,"fixtures":before,"ground_cover":cover,"modern_trees":modern_trees})
if not levels.save_current_level(): raise RuntimeError("Cannot save CamelotHills")
(ROOT/"enhancement-report.json").write_text(json.dumps(report,indent=2))
ue.log("DAOC_ENHANCEMENT_COMPLETE " + json.dumps(report))
