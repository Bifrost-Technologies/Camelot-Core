// Character export: retain canonical hierarchy and resolve DAoC's external bonelist.
struct ExportBone
{
    std::shared_ptr<NiNode> node;
    int parent;
    Transform global;
    std::string name;
};
void collectBones(const std::shared_ptr<NiNode> &n, int parent, const Transform &global,
                  std::vector<ExportBone> &bones, std::unordered_set<const NiNode *> &visited)
{
    if (!n)
        return;
    if (!visited.insert(n.get()).second || bones.size() > 512)
        throw std::runtime_error("Invalid skeleton hierarchy");
    const int index = int(bones.size());
    const auto world = global.child(*n);
    std::string name = n->name;
    for (const auto &bone : bones)
        if (lower(bone.name) == lower(name))
        {
            // Several shipped skeletons contain an identically named IK helper
            // under the real cloak control. Keep its transform and hierarchy but
            // give the hidden helper a unique UE name; weighted bones keep theirs.
            name += (n->flags & 16) ? "__helper_" : "__bone_";
            name += std::to_string(index);
            break;
        }
    bones.push_back({n, parent, world, name});
    for (const auto &c : n->children)
        if (auto child = std::dynamic_pointer_cast<NiNode>(c.object()))
            collectBones(child, index, world, bones, visited);
}
void vectorJson(std::ostream &out, Vec3 p) { out << '[' << p.x << ',' << p.y << ',' << p.z << ']'; }
void skeletalExport(int argc, char **argv)
{
    // --skeletal skeleton.nif output.json part.nif [...]
    std::ifstream skeletonInput(argv[2], std::ios::binary);
    if (!skeletonInput)
        throw std::runtime_error("Missing skeleton");
    NiFile skeleton(skeletonInput);
    std::vector<ExportBone> bones;
    std::unordered_set<const NiNode *> visited;
    for (const auto &root : skeleton.root_nodes())
        collectBones(std::dynamic_pointer_cast<NiNode>(root.object()), -1, {}, bones, visited);
    if (bones.empty())
        throw std::runtime_error("No skeleton bones");
    std::ostringstream out;
    out << std::setprecision(9) << "{\"version\":1,\"bones\":[";
    for (size_t i = 0; i < bones.size(); ++i)
    {
        if (i)
            out << ',';
        const auto &b = bones[i];
        out << "{\"name\":" << quote(b.name) << ",\"parent\":" << b.parent << ",\"translation\":";
        vectorJson(out, b.node->translation);
        out << ",\"rotation\":[";
        for (int j = 0; j < 9; ++j)
        {
            if (j)
                out << ',';
            number(out, b.node->rotation[j]);
        }
        out << "],\"scale\":" << b.node->scale << '}';
    }
    out << "],\"sections\":[";
    bool first = true;
    for (int part = 4; part < argc; ++part)
    {
        std::ifstream input(argv[part], std::ios::binary);
        if (!input)
            throw std::runtime_error("Missing character part");
        NiFile file(input);
        for (const auto &pair : file.objects())
            if (auto g = std::dynamic_pointer_cast<NiGeometry>(pair.second))
            {
                auto skin = g->skin_instance.object();
                auto data = g->data.object();
                if (!skin || !data || data->vertices.empty())
                    continue;
                auto sd = skin->data.object();
                if (!sd || !sd->has_vertex_weights || sd->bone_list.size() != skin->bones.size())
                    throw std::runtime_error("Unsupported/missing skin weights");
                std::vector<std::string> names;
                for (const auto &extra : g->extra_data)
                    if (auto list = std::dynamic_pointer_cast<NiStringsExtraData>(extra.object()); list && lower(list->name) == "bonelist")
                        names = list->extra_string_data;
                const bool external = !names.empty();
                if (names.empty())
                    for (const auto &ref : skin->bones)
                    {
                        if (!ref.object())
                            throw std::runtime_error("Missing bone reference");
                        names.push_back(ref.object()->name);
                    }
                if (names.size() != sd->bone_list.size())
                    throw std::runtime_error("bonelist/skin count mismatch");
                std::vector<std::vector<std::pair<int, float>>> weights(data->vertices.size());
                std::vector<Vec3> positions(data->vertices.size()), normals(data->vertices.size());
                for (size_t i = 0; i < names.size(); ++i)
                {
                    const auto &bd = sd->bone_list[i];
                    if (std::none_of(bd.vertex_weights.begin(), bd.vertex_weights.end(), [](const auto &w)
                                     { return w.weight != 0; }))
                        continue;
                    int index = -1;
                    if (!external && std::string(argv[2]) == argv[part])
                    {
                        // Embedded skeletons can legitimately repeat bone names.
                        // Resolve their actual NIF block identity, never a guessed name.
                        const auto found = skeleton.objects().find(skin->bones[i].ref_id());
                        if (found != skeleton.objects().end())
                            for (size_t j = 0; j < bones.size(); ++j)
                                if (bones[j].node.get() == found->second.get())
                                    index = int(j);
                    }
                    else
                        for (size_t j = 0; j < bones.size(); ++j)
                            if (lower(bones[j].name) == lower(names[i]))
                                index = int(j);
                    if (index < 0)
                        throw std::runtime_error("Missing canonical bone: " + names[i]);
                    const auto bind = bones[index].global.child(bd.transform.rotation, bd.transform.scale, bd.transform.translation);
                    for (const auto &w : bd.vertex_weights)
                    {
                        if (w.index >= positions.size() || !std::isfinite(w.weight) || w.weight < 0)
                            throw std::runtime_error("Invalid influence");
                        if (w.weight == 0)
                            continue;
                        weights[w.index].push_back({index, w.weight});
                        auto p = bind.point(data->vertices[w.index]);
                        auto &sum = positions[w.index];
                        sum.x += p.x * w.weight;
                        sum.y += p.y * w.weight;
                        sum.z += p.z * w.weight;
                        if (w.index < data->normals.size())
                        {
                            auto n = bind.vector(data->normals[w.index]);
                            auto &s = normals[w.index];
                            s.x += n.x * w.weight;
                            s.y += n.y * w.weight;
                            s.z += n.z * w.weight;
                        }
                    }
                }
                std::vector<Triangle> tris;
                if (auto d = std::dynamic_pointer_cast<NiTriShapeData>(data))
                    tris = d->triangles;
                if (auto d = std::dynamic_pointer_cast<NiTriStripsData>(data))
                    for (const auto &strip : d->points)
                        for (size_t i = 2; i < strip.size(); ++i)
                        {
                            Triangle t;
                            t.x = strip[i - 2];
                            t.y = strip[i - 1];
                            t.z = strip[i];
                            if (i & 1)
                                std::swap(t.x, t.y);
                            if (t.x != t.y && t.y != t.z && t.x != t.z)
                                tris.push_back(t);
                        }
                if (tris.empty())
                    throw std::runtime_error("No character triangles");
                Material mat = properties(*g, {});
                if (!first)
                    out << ',';
                first = false;
                out << "{\"texture\":" << quote(mat.texture) << ",\"alphaFlags\":" << mat.flags << ",\"threshold\":" << mat.threshold << ",\"diffuse\":[";
                for (int j = 0; j < 4; ++j)
                {
                    if (j)
                        out << ',';
                    out << mat.diffuse[j];
                }
                out << "],\"vertices\":[";
                for (size_t i = 0; i < positions.size(); ++i)
                {
                    float total = 0;
                    for (auto w : weights[i])
                        total += w.second;
                    if (total < 1e-6)
                        throw std::runtime_error("Unweighted vertex");
                    auto p = positions[i];
                    p.x /= total;
                    p.y /= total;
                    p.z /= total;
                    auto n = normals[i];
                    const auto length = std::sqrt(n.x * n.x + n.y * n.y + n.z * n.z);
                    if (length > 0)
                    {
                        n.x /= length;
                        n.y /= length;
                        n.z /= length;
                    }
                    Vec2 uv{};
                    if (mat.uv < data->uv_sets.size() && i < data->uv_sets[mat.uv].size())
                        uv = data->uv_sets[mat.uv][i];
                    if (i)
                        out << ',';
                    out << '[' << p.x << ',' << p.y << ',' << p.z << ',' << n.x << ',' << n.y << ',' << n.z << ',' << uv.x << ',' << uv.y << ']';
                }
                out << "],\"weights\":[";
                for (size_t i = 0; i < weights.size(); ++i)
                {
                    if (i)
                        out << ',';
                    out << '[';
                    for (size_t j = 0; j < weights[i].size(); ++j)
                    {
                        if (j)
                            out << ',';
                        out << '[' << weights[i][j].first << ',' << weights[i][j].second << ']';
                    }
                    out << ']';
                }
                out << "],\"indices\":[";
                bool ft = true;
                for (auto t : tris)
                {
                    if (t.x >= positions.size() || t.y >= positions.size() || t.z >= positions.size())
                        throw std::runtime_error("Invalid character triangle");
                    if (!ft)
                        out << ',';
                    ft = false;
                    out << t.x << ',' << t.y << ',' << t.z;
                }
                out << "]}";
            }
    }
    if (first)
        throw std::runtime_error("No skinned geometry");
    out << "]}";
    std::ofstream result(argv[3]);
    result << out.str();
    if (!result)
        throw std::runtime_error("Cannot save character export");
}
