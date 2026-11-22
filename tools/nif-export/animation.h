// KFA files use a parallel list of bone identifiers and keyframe controllers.
// Export raw keys; the preparation tool samples them into UE local bone tracks.
void animationExport(const char *inputPath, const char *outputPath)
{
    std::ifstream input(inputPath, std::ios::binary);
    if (!input)
        throw std::runtime_error("Missing animation");
    NiFile file(input);
    std::ofstream out(outputPath);
    out << std::setprecision(9) << "{\"tracks\":[";
    bool first = true;
    for (const auto &root : file.root_nodes())
        if (auto n = std::dynamic_pointer_cast<NiObjectNET>(root.object()))
        {
            std::vector<std::string> names;
            std::unordered_set<const NiExtraData *> seen;
            for (const auto &ref : n->extra_data)
                for (auto e = ref.object(); e; e = e->next_extra_data.object())
                {
                    if (!seen.insert(e.get()).second)
                        break;
                    if (auto s = std::dynamic_pointer_cast<NiStringExtraData>(e))
                        names.push_back(s->string_data);
                }
            size_t index = 0;
            std::unordered_set<const NiTimeController *> visited;
            for (auto c = n->controller.object(); c; c = c->next_controller.object())
            {
                if (!visited.insert(c.get()).second)
                    throw std::runtime_error("Cyclic animation controllers");
                auto kc = std::dynamic_pointer_cast<NiKeyframeController>(c);
                if (!kc)
                    throw std::runtime_error("Unsupported KFA controller");
                if (index >= names.size())
                    throw std::runtime_error("KFA bone/controller count mismatch");
                auto d = kc->data.object();
                if (!first)
                    out << ',';
                first = false;
                out << "{\"bone\":" << quote(names[index++]) << ",\"start\":" << c->start_time << ",\"stop\":" << c->stop_time << ",\"frequency\":" << c->frequency << ",\"phase\":" << c->phase;
                if (auto target = std::dynamic_pointer_cast<NiAVObject>(c->target.object()))
                {
                    out << ",\"translation\":";
                    vectorJson(out, target->translation);
                    out << ",\"rotation\":[";
                    for (int i = 0; i < 9; ++i)
                    {
                        if (i)
                            out << ',';
                        out << target->rotation[i];
                    }
                    out << "],\"scale\":" << target->scale;
                }
                if (!d)
                {
                    out << ",\"rotationType\":0,\"rotations\":[],\"euler\":[],\"translationType\":0,\"translations\":[],\"scaleType\":0,\"scales\":[]}";
                    continue;
                }
                out << ",\"rotationType\":" << int(d->key_type) << ",\"rotations\":[";
                for (size_t i = 0; i < d->quaternion_keys.size(); ++i)
                {
                    if (i)
                        out << ',';
                    const auto &k = d->quaternion_keys[i];
                    out << '[' << k.time << ',' << k.value.x << ',' << k.value.y << ',' << k.value.z << ',' << k.value.w << ']';
                }
                out << ']';
                out << ",\"euler\":[";
                for (size_t axis = 0; axis < d->rotations.size(); ++axis)
                {
                    if (axis)
                        out << ',';
                    const auto &group = d->rotations[axis];
                    out << "{\"type\":" << int(group.interpolation) << ",\"keys\":[";
                    for (size_t i = 0; i < group.values.size(); ++i)
                    {
                        if (i)
                            out << ',';
                        const auto &k = group.values[i];
                        out << '[' << k.time << ',' << k.value << ',' << k.forward << ',' << k.backward << ']';
                    }
                    out << "]}";
                }
                out << ']';
                out << ",\"translationType\":" << int(d->translations.interpolation) << ",\"translations\":[";
                for (size_t i = 0; i < d->translations.values.size(); ++i)
                {
                    if (i)
                        out << ',';
                    const auto &k = d->translations.values[i];
                    out << '[' << k.time << ',' << k.value.x << ',' << k.value.y << ',' << k.value.z << ',' << k.forward.x << ',' << k.forward.y << ',' << k.forward.z << ',' << k.backward.x << ',' << k.backward.y << ',' << k.backward.z << ']';
                }
                out << ']';
                out << ",\"scaleType\":" << int(d->scales.interpolation) << ",\"scales\":[";
                for (size_t i = 0; i < d->scales.values.size(); ++i)
                {
                    if (i)
                        out << ',';
                    const auto &k = d->scales.values[i];
                    out << '[' << k.time << ',' << k.value << ',' << k.forward << ',' << k.backward << ']';
                }
                out << "]}";
            }
            if (index != names.size())
                throw std::runtime_error("KFA unused bone identifiers");
        }
    out << "]}";
    if (first || !out)
        throw std::runtime_error("No animation tracks exported");
}
