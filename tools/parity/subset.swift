// Compares cut-down fonts with the whole ones, as macOS draws them.
// usage: swift subset.swift CUT WHOLE [CUT WHOLE]...
import CoreText
import Foundation

func open(_ path: String) -> CTFont? {
    guard let data = FileManager.default.contents(atPath: path), let d = CTFontManagerCreateFontDescriptorFromData(data as CFData) else { return nil }
    return CTFontCreateWithFontDescriptor(d, 1000, nil)
}
func shape(_ f: CTFont, _ c: UnicodeScalar) -> (String, CGFloat)? {
    var u = Array(String(c).utf16), g = [CGGlyph](repeating: 0, count: u.count)
    guard CTFontGetGlyphsForCharacters(f, &u, &g, u.count) else { return nil }
    var steps = ""
    CTFontCreatePathForGlyph(f, g[0], nil)?.applyWithBlock { e in
        let n = [CGPathElementType.moveToPoint: 1, .addLineToPoint: 1, .addQuadCurveToPoint: 2, .addCurveToPoint: 3][e.pointee.type] ?? 0
        steps += "\(e.pointee.type.rawValue)" + (0..<n).map { " \(Int(e.pointee.points[$0].x.rounded())),\(Int(e.pointee.points[$0].y.rounded()))" }.joined()
    }
    var a = CGSize.zero
    CTFontGetAdvancesForGlyphs(f, .horizontal, g, &a, 1)
    return (steps, a.width)
}
let args = Array(CommandLine.arguments.dropFirst())
var bad = 0
for i in stride(from: 0, to: args.count - 1, by: 2) {
    guard let cut = open(args[i]), let whole = open(args[i + 1]) else { print("can't open \(args[i])"); bad += 1; continue }
    let set = CTFontCopyCharacterSet(cut) as CharacterSet
    var n = 0
    for v in UInt32(0)...0x10FFFF {
        // macOS shows a hyphen for these two where a font lacks them
        guard let c = UnicodeScalar(v), set.contains(c), v != 0x2010, v != 0x2011 else { continue }
        n += 1
        guard let a = shape(cut, c), let b = shape(whole, c) else { print("no \(v) in \(args[i])"); bad += 1; continue }
        if a != b { print("character \(v) differs in \(args[i])"); bad += 1 }
    }
    print("\(n) characters in \((args[i] as NSString).lastPathComponent)")
    if n == 0 { bad += 1 }
}
print("\(bad) differ")
exit(bad == 0 ? 0 : 1)
