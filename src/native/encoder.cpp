#include "encoder.hpp"
#include "output.hpp"
#include "unicode.hpp"
#include <algorithm>
#include <cmath>
#include <cstring>
#include <type_traits>
#include <new>

namespace cjson5 {
namespace {

}  // namespace
Document snapshot(const ParsedDocument& parsed) {
    // Reverse postorder gives each parent a lower index than its children,
    // as required by the encoder. Keep sibling order in the child lists.
    Document doc;
    const auto count = parsed.nodes.size();
    doc.nodes.resize(count);
    std::vector<std::size_t> values;
    for (std::size_t i = 0; i < count; ++i) {
        const auto& input = parsed.nodes[i];
        const auto index = count - 1 - i;
        auto& node = doc.nodes[index];
        node.kind = input.kind;
        if (input.container()) {
            if (input.size > values.size()) throw std::invalid_argument("Missing parsed children");
            const auto first = values.size() - input.size;
            node.children.assign(values.begin() + first, values.end());
            if (input.kind == Kind::object) {
                node.keys.reserve(input.size);
                for (const auto child : node.children) {
                    const auto key = parsed.key(parsed.nodes[count - 1 - child]);
                    node.keys.emplace_back(key.data, key.size);
                }
            }
            values.resize(first);
        } else {
            const auto text = parsed.text(input);
            node.text.assign(text.data, text.size);
        }
        values.push_back(index);
    }
    if (values.size() != 1) throw std::invalid_argument("Invalid parsed document");
    return doc;
}

template<class Text>
Text render_impl(const Document& doc, const EncodeOptions& opts,
                      const std::atomic<bool>* cancel) {
    check_cancel(cancel);
    if (doc.nodes.empty()) throw std::invalid_argument("Empty encoder snapshot");
    validate_format(opts, cancel);
    std::vector<bool> incoming(doc.nodes.size(), false);
    incoming[0] = true;
    for (std::size_t i = 0; i < doc.nodes.size(); ++i) {
        if (i % 256 == 0) check_cancel(cancel);
        const auto& n = doc.nodes[i];
        if (!incoming[i]) throw std::invalid_argument("Unreachable snapshot node");
        const bool container = n.kind == Kind::array || n.kind == Kind::object;
        if ((!container && !n.children.empty()) ||
            (n.kind == Kind::object ? n.keys.size() != n.children.size() : !n.keys.empty()))
            throw std::invalid_argument("Invalid snapshot children/keys");
        std::size_t edge_count = 0;
        for (const auto child : n.children) {
            if (edge_count++ % 256 == 0) check_cancel(cancel);
            if (child <= i || child >= doc.nodes.size() || incoming[child])
                throw std::invalid_argument("Snapshot must be a forward tree");
            incoming[child] = true;
        }
        if (!container && n.kind != Kind::string && n.kind != Kind::null) {
            try { validate_literal(n.text, cancel); }
            catch (const ParseError&) { throw std::invalid_argument("Invalid snapshot literal"); }
        }
    }
    Output<Text> out(opts, cancel);
    struct Frame { std::size_t index, next, depth; bool opened; };
    std::vector<Frame> stack{{0, 0, 0, false}};
    std::size_t steps = 0;
    while (!stack.empty()) {
        if (steps++ % 256 == 0) check_cancel(cancel);
        auto& f = stack.back();
        const auto& n = doc.nodes[f.index];
        const bool object = n.kind == Kind::object;
        if (!object && n.kind != Kind::array) {
            if (n.kind == Kind::string) out.quoted({n.text.data(), n.text.size()});
            else if (n.kind == Kind::null) out.add(U"null");
            else out.add(n.text);
            stack.pop_back();
            continue;
        }
        if (!f.opened) { out.ascii(object ? U'{' : U'['); f.opened = true; }
        if (f.next == n.children.size()) {
            out.close(object, n.children.empty(), f.depth);
            stack.pop_back();
            continue;
        }
        out.item(!f.next, f.depth + 1);
        if (object) {
            const auto& key = n.keys[f.next];
            out.key({key.data(), key.size()});
        }
        const auto child = n.children[f.next++];
        const auto depth = f.depth + 1;
        stack.push_back({child, 0, depth, false});
    }
    return out.finish();
}
std::u32string render(const Document& doc, const EncodeOptions& opts,
                      const std::atomic<bool>* cancel) {
    return render_impl<std::u32string>(doc, opts, cancel);
}
std::string render_utf8(const Document& doc, const EncodeOptions& opts,
                        const std::atomic<bool>* cancel) {
    return render_impl<std::string>(doc, opts, cancel);
}

bool Builtins::try_fixed(double value) {
    unsigned long long coefficient;
    bool negative;
    unsigned places;
    if (!fixed_decimal(value, coefficient, negative, places)) return false;
    const auto tag = (negative ? negative_decimal : positive_decimal) + places;
    append({tag, static_cast<long long>(coefficient)});
    return true;
}

// Each container consumes exactly its declared children. Preorder avoids
// storing edges or validating a second graph of arbitrary child indexes.
template<class Text, bool Prechecked, bool NativeUnits>
Text render_builtins_impl(const Builtins& doc, const EncodeOptions& opts) {
    validate_format(opts, nullptr);
    Output<Text, Prechecked, NativeUnits> out(opts, nullptr);
    out.reserve(doc);
    struct Frame { bool object; long long remaining; bool first; };
    std::vector<Frame> stack;
    std::size_t index = 0, offset = 0, extra = 0, narrow = 0;
    auto next = [&]() {
        if (index == doc.tokens.size()) throw std::invalid_argument("Missing builtin value");
        const auto entry = doc.tokens[index++];
        long long value = entry.payload;
        if (value == Builtins::extended) {
            if (extra == doc.overflow.size()) throw std::invalid_argument("Missing builtin payload");
            value = doc.overflow[extra++];
        }
        return Builtins::Token(entry.tag, value);
    };
    auto read = [&](long long length) -> TextView {
        if (length < 0 || static_cast<unsigned long long>(length) > doc.text.size() - offset)
            throw std::invalid_argument("Invalid builtin text length");
        const auto* data = doc.text.data() + offset;
        offset += static_cast<std::size_t>(length);
        return {data, static_cast<std::size_t>(length)};
    };
    auto write_string = [&](const Builtins::Token& token, bool key) {
        if (token.tag != Builtins::ascii_tag) {
            const auto view = read(token.value);
            if (key) out.key(view);
            else out.quoted(view);
            return;
        }
        if (token.value < 0 ||
            static_cast<unsigned long long>(token.value) > doc.ascii.size() - narrow)
            throw std::invalid_argument("Invalid ASCII field");
        const auto count = static_cast<std::size_t>(token.value);
        const auto* data = doc.ascii.data() + narrow;
        narrow += count;
        if (!key || opts.quote_keys) {
            out.quoted_ascii(data, count);
            if (key) out.separator(opts.key_separator);
            return;
        }
        // Bare-key formatting shares the Unicode identifier policy. Keep
        // common short keys on the stack, with bounded heap storage otherwise.
        char32_t short_field[Builtins::short_limit];
        std::u32string long_field;
        if (count > Builtins::short_limit) long_field.resize(count);
        auto* field = count <= Builtins::short_limit ? short_field : &long_field[0];
        for (std::size_t i = 0; i < count; ++i) {
            field[i] = static_cast<unsigned char>(data[i]);
            if (field[i] > 0x7f) throw std::invalid_argument("Invalid ASCII field");
        }
        out.key({field, count});
    };
    std::u32string literal;
    do {
        if (!stack.empty()) {
            auto& parent = stack.back();
            if (!parent.remaining) {
                out.close(parent.object, parent.first, stack.size() - 1);
                stack.pop_back();
                continue;
            }
            out.item(parent.first, stack.size());
            parent.first = false;
            --parent.remaining;
            if (parent.object) {
                const auto key = next();
                if (key.tag != static_cast<unsigned>(Kind::string) && key.tag != Builtins::ascii_tag)
                    throw std::invalid_argument("Missing builtin key");
                write_string(key, true);
            }
        }
        const auto token = next();
        if (token.tag == Builtins::ascii_tag) {
            write_string(token, false);
            continue;
        }
        if (token.tag >= Builtins::positive_decimal) {
            const bool negative = token.tag >= Builtins::negative_decimal;
            const auto places = token.tag -
                (negative ? Builtins::negative_decimal : Builtins::positive_decimal);
            if (!places || places > max_places || token.value < 0)
                throw std::invalid_argument("Invalid fixed decimal");
            out.decimal(static_cast<unsigned long long>(token.value), negative, places);
            continue;
        }
        const auto kind = static_cast<Kind>(token.tag);
        switch (kind) {
        case Kind::array:
        case Kind::object:
            if (token.value < 0) throw std::invalid_argument("Negative child count");
            out.ascii(kind == Kind::object ? U'{' : U'[');
            stack.push_back({kind == Kind::object, token.value, true});
            break;
        case Kind::string: write_string(token, false); break;
        case Kind::integer: out.integer(token.value); break;
        case Kind::floating: {
            const auto text = read(token.value);
            literal.assign(text.data, text.size);
            validate_literal(literal);
            out.add(literal);
            break;
        }
        case Kind::boolean:
            if (token.value) out.add(U"true");
            else out.add(U"false");
            break;
        case Kind::null: out.add(U"null"); break;
        default: throw std::invalid_argument("Invalid builtin token");
        }
    } while (!stack.empty());
    if (index != doc.tokens.size() || offset != doc.text.size() ||
        extra != doc.overflow.size() || narrow != doc.ascii.size())
        throw std::invalid_argument("Extra builtin data");
    return out.finish();
}

// Each input character is consumed once. ASCII escaping needs at most six
// output units; a wide character at most twelve (an escaped surrogate pair).
// Sixty-four units per token cover numeric spelling, quotes, both separators,
// delimiters and trailing commas. Pretty/bare-key formats keep per-write checks.
// Division/subtraction checks avoid overflow while proving both the character
// cap and native storage cap before using the prechecked writer.
template<class Text>
bool prechecked_output(const Builtins& doc, const EncodeOptions& opts) {
    if (opts.pretty || !opts.quote_keys || opts.item_separator.size() > 2 || opts.key_separator.size() > 2)
        return false;
    auto remaining = std::min(opts.max_size, Text{}.max_size());
    const auto fits = [&](std::size_t count, std::size_t width) {
        if (count > remaining / width) return false;
        remaining -= count * width;
        return true;
    };
    return fits(doc.ascii.size(), 6) && fits(doc.text.size(), 12) && fits(doc.tokens.size(), 64);
}
template<class Text, bool NativeUnits = !std::is_same<Text, std::string>::value>
Text render_builtins(const Builtins& doc, const EncodeOptions& opts) {
    if (prechecked_output<Text>(doc, opts)) return render_builtins_impl<Text, true, NativeUnits>(doc, opts);
    return render_builtins_impl<Text, false, NativeUnits>(doc, opts);
}

std::string render_latin1(const Builtins& doc, const EncodeOptions& opts) {
    return render_builtins<std::string, true>(doc, opts);
}
std::u16string render_bmp(const Builtins& doc, const EncodeOptions& opts) {
    return render_builtins<std::u16string>(doc, opts);
}
std::string render_utf8(const Builtins& doc, const EncodeOptions& opts) {
    return render_builtins<std::string>(doc, opts);
}
std::u32string render(const Builtins& doc, const EncodeOptions& opts) {
    return render_builtins<std::u32string>(doc, opts);
}
}  // namespace cjson5
