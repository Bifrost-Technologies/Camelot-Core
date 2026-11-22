// Uses the native port of the C# NIF reader. Geometry stays in raw DAoC units,
// Z up; the actor applies the same unit factor as terrain and fixture positions.
#include "niflib/ni_file.h"
#include "niflib/ni_geometry.h"
#include "niflib/ni_scene_variants.h"
#include "niflib/ni_textures.h"
#include "niflib/ni_skinning.h"
#include "niflib/ni_extra_data.h"
#include "niflib/ni_morph.h"
#include <fstream>
#include <iostream>
#include <iomanip>
#include <sstream>
#include <cmath>
#include <algorithm>
#include <unordered_set>
using namespace niflib;
struct Transform
{
    float m[9]{1, 0, 0, 0, 1, 0, 0, 0, 1};
    Vec3 t{};
    Vec3 vector(Vec3 p) const { return {m[0] * p.x + m[1] * p.y + m[2] * p.z, m[3] * p.x + m[4] * p.y + m[5] * p.z, m[6] * p.x + m[7] * p.y + m[8] * p.z}; }
    Vec3 point(Vec3 p) const
    {
        auto q = vector(p);
        return {q.x + t.x, q.y + t.y, q.z + t.z};
    }
    Transform child(const NiAVObject &n) const
    {
        return child(n.rotation, n.scale, n.translation);
    }
    Transform child(const std::array<float, 9> &rotation, float scale, Vec3 translation) const
    {
        Transform r;
        r.t = point(translation);
        for (int i = 0; i < 3; ++i)
            for (int j = 0; j < 3; ++j)
            {
                r.m[i * 3 + j] = 0;
                // read_matrix33 stores the transpose for the C# row-vector convention.
                // This exporter uses column vectors, so transpose it back when composing.
                for (int k = 0; k < 3; ++k)
                    r.m[i * 3 + j] += m[i * 3 + k] * rotation[j * 3 + k] * scale;
            }
        return r;
    }
    float determinant() const { return m[0] * (m[4] * m[8] - m[5] * m[7]) - m[1] * (m[3] * m[8] - m[5] * m[6]) + m[2] * (m[3] * m[7] - m[4] * m[6]); }
};
std::string lower(std::string s)
{
    for (auto &c : s)
        c = static_cast<char>(std::tolower(static_cast<unsigned char>(c)));
    return s;
}
std::string quote(const std::string &s)
{
    std::string r = "\"";
    for (unsigned char c : s)
    {
        if (c == '"' || c == '\\')
            r += '\\';
        if (c < 32)
            r += ' ';
        else
            r += c;
    }
    return r + '"';
}
void number(std::ostream &out, float f)
{
    if (!std::isfinite(f))
        throw std::runtime_error("Non-finite vertex data");
    out << f;
}
struct Material
{
    std::string texture;
    float diffuse[4]{1, 1, 1, 1};
    unsigned flags = 0, threshold = 128, uv = 0;
};
Material properties(const NiAVObject &n, Material m)
{
    for (const auto &ref : n.properties)
    {
        if (auto p = std::dynamic_pointer_cast<NiTexturingProperty>(ref.object()); p && p->base_texture)
        {
            m.uv = p->base_texture->uv_set_index;
            if (auto s = p->base_texture->source.object())
                m.texture = s->file_name;
            if (p->base_texture->has_texture_transform)
                throw std::runtime_error("Texture transforms require an explicit conversion");
        }
        if (auto p = std::dynamic_pointer_cast<NiMaterialProperty>(ref.object()))
        {
            m.diffuse[0] = p->diffuse_color.x;
            m.diffuse[1] = p->diffuse_color.y;
            m.diffuse[2] = p->diffuse_color.z;
            m.diffuse[3] = p->alpha;
        }
        if (auto p = std::dynamic_pointer_cast<NiAlphaProperty>(ref.object()))
        {
            m.flags = p->flags;
            m.threshold = p->threshold;
        }
    }
    return m;
}
void walk(const std::shared_ptr<NiAVObject> &n, const Transform &parent, Material mat, std::ostream &out, bool &first, std::unordered_set<const NiAVObject *> &active, unsigned depth = 0)
{
    if (!n)
        return;
    if (depth > 256 || !active.insert(n.get()).second)
        throw std::runtime_error("Cyclic/deep NIF scene graph");
    const auto name = lower(n->name);
    // Match ClientMesh.cs: collision/picking proxies and helper branches are not scenery.
    if (name == "bv")
    {
        active.erase(n.get());
        return;
    }
    for (auto prefix : {"collidee", "pickee", "anim", "portal", "bounding", "!lod_cullme", "!visible_damaged", "shadowcaster"})
        if (name.rfind(prefix, 0) == 0)
        {
            active.erase(n.get());
            return;
        }
    if (n->flags & 1)
    {
        active.erase(n.get());
        return;
    }
    if (!std::isfinite(n->scale))
        throw std::runtime_error("Non-finite node scale in " + n->name);
    const auto transform = parent.child(*n);
    mat = properties(*n, mat);
    if (auto g = std::dynamic_pointer_cast<NiGeometry>(n))
    {
        auto data = g->data.object();
        std::vector<Triangle> tris;
        if (auto shape = std::dynamic_pointer_cast<NiTriShapeData>(data))
            tris = shape->triangles;
        if (auto strips = std::dynamic_pointer_cast<NiTriStripsData>(data))
            for (const auto &strip : strips->points)
                for (size_t i = 2; i < strip.size(); ++i)
                {
                    Triangle t;
                    t.x = strip[i - 2];
                    t.y = strip[i - 1];
                    t.z = strip[i];
                    if (i & 1)
                        std::swap(t.x, t.y);
                    if (t.x != t.y && t.y != t.z && t.z != t.x)
                        tris.push_back(t);
                }
        if (data && !data->vertices.empty() && !tris.empty())
        {
            if (!first)
                out << ',';
            first = false;
            out << "{\"texture\":" << quote(mat.texture) << ",\"alphaFlags\":" << mat.flags << ",\"threshold\":" << mat.threshold << ",\"diffuse\":[";
            for (int i = 0; i < 4; ++i)
            {
                if (i)
                    out << ',';
                number(out, mat.diffuse[i]);
            }
            out << "],\"vertices\":[";
            for (size_t i = 0; i < data->vertices.size(); ++i)
            {
                if (i)
                    out << ',';
                auto p = transform.point(data->vertices[i]);
                Vec3 normal{};
                if (i < data->normals.size())
                    normal = transform.vector(data->normals[i]);
                const float len = std::sqrt(normal.x * normal.x + normal.y * normal.y + normal.z * normal.z);
                if (len > 0)
                {
                    normal.x /= len;
                    normal.y /= len;
                    normal.z /= len;
                }
                Vec2 uv{};
                if (mat.uv < data->uv_sets.size() && i < data->uv_sets[mat.uv].size())
                    uv = data->uv_sets[mat.uv][i];
                // Shipped scenery includes FLOAT_MAX/2 sentinel UVs (church,
                // transit stations). These cannot represent texture coordinates.
                // Repair only this attribute; invalid geometry remains an error.
                if (!std::isfinite(uv.x) || std::abs(uv.x) > 1e6f)
                {
                    std::cerr << "Repairing invalid U in " << n->name << " vertex " << i << '\n';
                    uv.x = 0;
                }
                if (!std::isfinite(uv.y) || std::abs(uv.y) > 1e6f)
                {
                    std::cerr << "Repairing invalid V in " << n->name << " vertex " << i << '\n';
                    uv.y = 0;
                }
                Color4 c{1, 1, 1, 1};
                if (i < data->vertex_colors.size())
                    c = data->vertex_colors[i];
                out << '[';
                float values[]{p.x, p.y, p.z, normal.x, normal.y, normal.z, uv.x, uv.y, c.r, c.g, c.b, c.a};
                for (int j = 0; j < 12; ++j)
                {
                    if (!std::isfinite(values[j]))
                        throw std::runtime_error("Non-finite attribute " + std::to_string(j) + " in " + n->name + " vertex " + std::to_string(i));
                    if (j)
                        out << ',';
                    number(out, values[j]);
                }
                out << ']';
            }
            out << "],\"indices\":[";
            bool ft = true;
            for (auto t : tris)
            {
                if (t.x >= data->vertices.size() || t.y >= data->vertices.size() || t.z >= data->vertices.size())
                    throw std::runtime_error("Triangle index outside vertex array");
                if (transform.determinant() < 0)
                    std::swap(t.y, t.z);
                if (!ft)
                    out << ',';
                ft = false;
                out << t.x << ',' << t.y << ',' << t.z;
            }
            out << "]}";
        }
    }
    if (auto node = std::dynamic_pointer_cast<NiNode>(n))
    {
        // Export the highest detail LOD once, not several coincident meshes.
        if (auto lod = std::dynamic_pointer_cast<NiLODNode>(n); lod && !node->children.empty())
        {
            auto ranges = lod->lod_levels;
            if (auto data = std::dynamic_pointer_cast<NiRangeLODData>(lod->lod_level_data.object()))
                ranges = data->lod_levels;
            size_t nearest = 0;
            for (size_t i = 1; i < std::min(ranges.size(), node->children.size()); ++i)
                if (ranges[i].near_extent < ranges[nearest].near_extent)
                    nearest = i;
            walk(node->children[nearest].object(), transform, mat, out, first, active, depth + 1);
        }
        else
            for (const auto &child : node->children)
                walk(child.object(), transform, mat, out, first, active, depth + 1);
    }
    active.erase(n.get());
}
#include "skeletal.h"
#include "animation.h"
int main(int argc, char **argv)
{
    if (argc == 4 && std::string(argv[1]) == "--animation")
    {
        try
        {
            animationExport(argv[2], argv[3]);
            return 0;
        }
        catch (const std::exception &e)
        {
            std::cerr << e.what() << '\n';
            return 1;
        }
    }
    if (argc >= 5 && std::string(argv[1]) == "--skeletal")
    {
        try
        {
            skeletalExport(argc, argv);
            return 0;
        }
        catch (const std::exception &e)
        {
            std::cerr << e.what() << '\n';
            return 1;
        }
    }
    if (argc == 3 && std::string(argv[1]) == "--inspect")
    {
        try
        {
            std::ifstream input(argv[2], std::ios::binary);
            NiFile file(input);
            for (const auto &pair : file.objects())
            {
                if (auto morph = std::dynamic_pointer_cast<NiMorphData>(pair.second))
                {
                    std::cout << "morph relative=" << int(morph->relative_targets) << " count=" << morph->num_morphs << '\n';
                    for (const auto &m : morph->morphs)
                        std::cout << " morph " << m.frame_name << '\n';
                }
                if (auto d = std::dynamic_pointer_cast<NiGeometryData>(pair.second))
                {
                    float a = 1, b = 0;
                    for (auto c : d->vertex_colors)
                    {
                        a = std::min(a, c.a);
                        b = std::max(b, c.a);
                    }
                    std::cout << "data colors=" << d->vertex_colors.size() << " alpha=" << a << ',' << b << " uvsets=" << d->uv_sets.size() << '\n';
                }
                if (auto e = std::dynamic_pointer_cast<NiStringExtraData>(pair.second))
                    std::cout << "extra " << e->name << '=' << e->string_data << '\n';
                if (auto e = std::dynamic_pointer_cast<NiStringsExtraData>(pair.second))
                    for (const auto &v : e->extra_string_data)
                        std::cout << "strings " << e->name << '=' << v << '\n';
                if (auto n = std::dynamic_pointer_cast<NiAVObject>(pair.second))
                {
                    std::cout << pair.first << " node " << n->name << " parent=" << (n->parent.lock() ? n->parent.lock()->name : "-") << " pos=" << n->translation.x << ',' << n->translation.y << ',' << n->translation.z << '\n';
                    std::cout << " flags=" << n->flags << " rot=";
                    for (auto v : n->rotation)
                        std::cout << v << ',';
                    std::cout << '\n';
                    if (auto node = std::dynamic_pointer_cast<NiNode>(n))
                    {
                        for (const auto &child : node->children)
                            std::cout << " child=" << (child.object() ? child.object()->name : "-") << '\n';
                    }
                    if (auto g = std::dynamic_pointer_cast<NiGeometry>(n))
                        if (auto s = g->skin_instance.object())
                        {
                            std::cout << " skin bones=" << s->bones.size() << " root=" << (s->skeleton_root.object() ? s->skeleton_root.object()->name : "-") << " vertices=" << (g->data.object() ? g->data.object()->vertices.size() : 0) << '\n';
                            for (const auto &bone : s->bones)
                                std::cout << " bone ref=" << bone.ref_id() << " name=" << (bone.object() ? bone.object()->name : "unresolved") << '\n';
                        }
                }
            }
            return 0;
        }
        catch (const std::exception &e)
        {
            std::cerr << e.what() << '\n';
            return 1;
        }
    }
    if (argc == 2 && std::string(argv[1]) == "--self-test")
    {
        // C# ReadMatrix33 transposes a +90 degree Z rotation for row vectors.
        const std::array<float, 9> rotation{0, 1, 0, -1, 0, 0, 0, 0, 1};
        Transform identity;
        const auto parent = identity.child(rotation, 1, {10, 0, 0});
        const auto nested = parent.child(rotation, 2, {3, 0, 0});
        const auto p = parent.point({1, 0, 0}), q = nested.point({1, 0, 0});
        if (std::abs(p.x - 10) > 1e-5 || std::abs(p.y - 1) > 1e-5 ||
            std::abs(q.x - 8) > 1e-5 || std::abs(q.y - 3) > 1e-5 || std::abs(q.z) > 1e-5)
        {
            std::cerr << "NIF row/column rotation, scale and hierarchy regression failed\n";
            return 1;
        }
        std::cout << "NIF C# matrix convention and nested transforms passed\n";
        return 0;
    }
    if (argc != 3)
    {
        std::cerr << "Usage: daoc_nif_export input.nif output.json\n";
        return 2;
    }
    try
    {
        std::ifstream input(argv[1], std::ios::binary);
        if (!input)
            throw std::runtime_error("Cannot open NIF");
        char header[12]{};
        input.read(header, sizeof(header));
        input.clear();
        input.seekg(0);
        if (std::string(header, 12).rfind("__IdvSpt_", 0) == 0)
            throw std::runtime_error("Unsupported SpeedTree asset: requires a SpeedTree conversion or foliage replacement");
        NiFile file(input);
        std::ostringstream body;
        body << std::setprecision(9);
        bool first = true;
        std::unordered_set<const NiAVObject *> active;
        for (const auto &root : file.root_nodes())
            walk(std::dynamic_pointer_cast<NiAVObject>(root.object()), {}, {}, body, first, active);
        if (first)
        {
            // Some shipped fixture NIFs are deliberately empty scene roots.
            // Distinguish them from an unsupported/hidden geometry failure.
            bool geometry = false;
            for (const auto &pair : file.objects())
                if (std::dynamic_pointer_cast<NiGeometry>(pair.second))
                    geometry = true;
            if (!geometry)
            {
                std::ofstream output(argv[2]);
                output << "{\"version\":1,\"empty\":true,\"sections\":[]}";
                if (!output)
                    throw std::runtime_error("Cannot write empty fixture record");
                return 0;
            }
            for (const auto &pair : file.objects())
                if (auto n = std::dynamic_pointer_cast<NiAVObject>(pair.second))
                    std::cerr << "node " << n->name << " flags=" << n->flags << '\n';
            throw std::runtime_error("No visible triangle geometry");
        }
        std::ofstream output(argv[2]);
        output << "{\"version\":1,\"sections\":[" << body.str() << "]}";
        if (!output)
            throw std::runtime_error("Cannot write mesh export");
        return 0;
    }
    catch (const std::exception &e)
    {
        std::cerr << argv[1] << ": " << e.what() << '\n';
        return 1;
    }
}
