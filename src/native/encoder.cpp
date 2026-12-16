#include "encoder.hpp"
#include "unicode.hpp"
#include <algorithm>
#include <new>

namespace cjson5 {
namespace {
bool formatting_space(char32_t c) {
    return c == U' ' || c == U'\t' || c == U'\r' || c == U'\n';
}
bool identifier(const std::u32string& text, bool ascii, const std::atomic<bool>* cancel) {
    if (text.empty() || !identifier_start(text[0])) return false;
    std::size_t checked = 0;
    for (const auto c : text) {
        if (checked++ % 65536 == 0) check_cancel(cancel);
        if (!identifier_part(c) || (ascii && c > 0xffff)) return false;
    }
    return true;
}
class Output {
    const EncodeOptions& opts;
    std::u32string text;
    const std::atomic<bool>* cancel;
    std::size_t until_check = 0;
    void poll(std::size_t count) {
        if (count >= until_check) { check_cancel(cancel); until_check = 65536; }
        until_check -= std::min(count, until_check);
    }
    void room(std::size_t count) const {
        if (count > opts.max_size - text.size()) throw OutputSizeError(opts.max_size);
        if (count > text.max_size() - text.size()) throw std::bad_alloc();
    }
public:
    Output(const EncodeOptions& options, const std::atomic<bool>* token)
        : opts(options), cancel(token) {}
    void add(char32_t c) { poll(1); room(1); text.push_back(c); }
    void add(const std::u32string& s) {
        room(s.size());
        for (std::size_t at = 0; at < s.size(); at += 65536) {
            check_cancel(cancel);
            text.append(s, at, std::min<std::size_t>(65536, s.size() - at));
        }
    }
    void hex(char32_t c) {
        static constexpr char32_t digits[] = U"0123456789abcdef";
        add(U"\\u");
        for (int shift = 12; shift >= 0; shift -= 4) add(digits[(c >> shift) & 15]);
    }
    void quoted(const std::u32string& s, bool bare = false) {
        const auto quote = opts.single_quotes ? U'\'' : U'"';
        if (!bare) add(quote);
        for (const auto c : s) {
            if (c > 0x10ffff) throw std::invalid_argument("Invalid Unicode code point");
            if (!bare && (c == quote || c == U'\\')) { add(U'\\'); add(c); }
            else if (c == U'\b') add(U"\\b");
            else if (c == U'\f') add(U"\\f");
            else if (c == U'\n') add(U"\\n");
            else if (c == U'\r') add(U"\\r");
            else if (c == U'\t') add(U"\\t");
            else if (c < 0x20 || (c >= 0xd800 && c <= 0xdfff) ||
                     c == 0x2028 || c == 0x2029 || (opts.ensure_ascii && c > 0x7f)) {
                if (c > 0xffff) {
                    hex(0xd800 + ((c - 0x10000) >> 10));
                    hex(0xdc00 + ((c - 0x10000) & 1023));
                } else hex(c);
            } else add(c);
        }
        if (!bare) add(quote);
    }
    void newline(std::size_t depth) {
        add(U'\n');
        const auto unit = opts.indent_spaces ? opts.indent_spaces : opts.indent.size();
        if (unit && depth > (opts.max_size - text.size()) / unit)
            throw OutputSizeError(opts.max_size);
        room(depth * unit);
        if (opts.indent_spaces) {
            for (std::size_t left = depth * unit; left;) {
                check_cancel(cancel);
                const auto count = std::min<std::size_t>(left, 65536);
                text.append(count, U' '); left -= count;
            }
        }
        else if (unit) for (std::size_t i = 0; i < depth; ++i) add(opts.indent);
    }
    std::u32string finish() { return std::move(text); }
};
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

std::u32string render(const Document& doc, const EncodeOptions& opts,
                      const std::atomic<bool>* cancel) {
    check_cancel(cancel);
    if (doc.nodes.empty()) throw std::invalid_argument("Empty encoder snapshot");
    std::size_t formatting_units = 0;
    auto space = [&](char32_t c) {
        if (formatting_units++ % 65536 == 0) check_cancel(cancel);
        return formatting_space(c);
    };
    for (const auto c : opts.indent)
        if (!space(c)) throw std::invalid_argument("Invalid indent");
    for (const auto* sep : {&opts.item_separator, &opts.key_separator}) {
        const auto first = sep == &opts.item_separator ? U',' : U':';
        if (sep->empty() || (*sep)[0] != first ||
            !std::all_of(sep->begin() + 1, sep->end(), space))
            throw std::invalid_argument("Invalid separator");
    }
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
            const auto scalar = parse(n.text, 0, cancel);
            if (scalar.nodes.size() != 1 || scalar.nodes[0].kind == Kind::string ||
                scalar.nodes[0].kind == Kind::array || scalar.nodes[0].kind == Kind::object ||
                scalar.nodes[0].pos != 0 ||
                (scalar.nodes[0].kind == Kind::null ? n.text != U"null" :
                 scalar.nodes[0].size != n.text.size()))
                throw std::invalid_argument("Invalid snapshot literal");
        }
    }
    Output out(opts, cancel);
    struct Frame { std::size_t index, next, depth; bool opened; };
    std::vector<Frame> stack{{0, 0, 0, false}};
    std::size_t steps = 0;
    while (!stack.empty()) {
        if (steps++ % 256 == 0) check_cancel(cancel);
        auto& f = stack.back();
        const auto& n = doc.nodes[f.index];
        const bool object = n.kind == Kind::object;
        if (!object && n.kind != Kind::array) {
            if (n.kind == Kind::string) out.quoted(n.text);
            else if (n.kind == Kind::null) out.add(U"null");
            else out.add(n.text);
            stack.pop_back();
            continue;
        }
        if (!f.opened) { out.add(object ? U'{' : U'['); f.opened = true; }
        if (f.next == n.children.size()) {
            if (!n.children.empty()) {
                if (opts.trailing_commas) out.add(U',');
                if (opts.pretty) out.newline(f.depth);
            }
            out.add(object ? U'}' : U']');
            stack.pop_back();
            continue;
        }
        if (f.next) out.add(opts.item_separator);
        if (opts.pretty) out.newline(f.depth + 1);
        if (object) {
            const auto& key = n.keys[f.next];
            out.quoted(key, !opts.quote_keys && identifier(key, opts.ensure_ascii, cancel));
            out.add(opts.key_separator);
        }
        const auto child = n.children[f.next++];
        const auto depth = f.depth + 1;
        stack.push_back({child, 0, depth, false});
    }
    return out.finish();
}
}  // namespace cjson5
