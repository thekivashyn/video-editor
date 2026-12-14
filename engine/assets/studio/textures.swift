// Create the studio's four original caption surfaces and preview them with the production renderer.
// Run with swift textures.swift [output-folder] from any directory.
import AppKit
import Foundation

let root = URL(fileURLWithPath: #filePath).deletingLastPathComponent().standardizedFileURL
let output = CommandLine.arguments.dropFirst().first.map { URL(fileURLWithPath: $0) } ?? root
let fm = FileManager.default
let width = 768, height = 252
let area = NSRect(x: 0, y: 0, width: width, height: height)

struct Seed {
    var state: UInt32
    mutating func unit() -> Double {
        state = 1_664_525 &* state &+ 1_013_904_223
        return Double(state) / 4_294_967_296
    }
}

func color(_ r: Double, _ g: Double, _ b: Double, _ a: Double = 1) -> NSColor {
    NSColor(srgbRed: r, green: g, blue: b, alpha: a)
}
func fill(_ rect: NSRect, _ ink: NSColor) {
    ink.setFill()
    NSBezierPath(rect: rect).fill()
}
func line(_ x: Double, _ y: Double, _ dx: Double, _ dy: Double,
          _ weight: Double, _ ink: NSColor) {
    let path = NSBezierPath()
    path.move(to: NSPoint(x: x, y: y))
    path.line(to: NSPoint(x: x + dx, y: y + dy))
    path.lineWidth = weight
    ink.setStroke()
    path.stroke()
}

func signalGrid() {
    fill(area, color(0.29, 0.57, 0.62))
    let ink = color(0.025, 0.19, 0.26)
    for x in stride(from: 0, to: width, by: 24) {
        line(Double(x), 0, 0, Double(height), x % 96 == 0 ? 1.6 : 0.8, ink.withAlphaComponent(0.60))
    }
    for y in stride(from: 0, to: height, by: 24) {
        line(0, Double(y), Double(width), 0, y % 96 == 0 ? 1.6 : 0.8, ink.withAlphaComponent(0.60))
    }
    for x in stride(from: 48, to: width, by: 96) {
        for y in stride(from: 48, to: height, by: 96) {
            let mark = color(0.87, 0.99, 0.91, 0.82)
            line(Double(x)-4, Double(y), 8, 0, 1.3, mark)
            line(Double(x), Double(y)-4, 0, 8, 1.3, mark)
        }
    }
}

func benchTicks() {
    fill(area, color(0.83, 0.72, 0.48))
    let ink = color(0.22, 0.17, 0.10)
    for row in 0..<4 {
        let y = Double(row) * 71 + 21
        let offset = row % 2 == 0 ? 0 : -40
        line(0, y, Double(width), 0, 1.2, ink.withAlphaComponent(0.62))
        for tick in 0..<105 {
            let length = tick % 10 == 0 ? 15.0 : (tick % 5 == 0 ? 9.0 : 4.0)
            line(Double(offset + tick * 8), y, 0, length, 1.2, ink.withAlphaComponent(0.83))
        }
    }
}

func kraftFibre() {
    fill(area, color(0.71, 0.41, 0.25))
    var rng = Seed(state: 3411)
    for i in 0..<11000 {
        let x = rng.unit() * Double(width), y = rng.unit() * Double(height)
        let fibre = pow(rng.unit(), 3) * 12 + 1
        let ink = i % 3 == 0 ? color(0.98, 0.86, 0.63, 0.50) : color(0.27, 0.13, 0.085, 0.38)
        line(x, y, fibre, (rng.unit()-0.5)*fibre, rng.unit()*0.9+0.35, ink)
    }
}

func brushedAlloy() {
    NSGradient(colors: [color(0.32,0.37,0.41), color(0.66,0.7,0.72),
                        color(0.45,0.49,0.50), color(0.73,0.75,0.73)])!
        .draw(in: area, angle: 14)
    var rng = Seed(state: 7239)
    for i in 0..<4600 {
        let x = rng.unit() * Double(width+120) - 120, y = rng.unit() * Double(height)
        let bright = i % 2 == 0 ? 1.0 : 0.0
        line(x, y, 8 + pow(rng.unit(), 2)*130, 0.6, rng.unit()*0.65+0.4,
             color(bright, bright, bright, 0.10 + rng.unit()*0.25))
    }
}

func bitmap(_ w: Int, _ h: Int, _ draw: () -> Void) -> NSBitmapImageRep {
    let bitmap = NSBitmapImageRep(bitmapDataPlanes: nil, pixelsWide: w, pixelsHigh: h,
        bitsPerSample: 8, samplesPerPixel: 4, hasAlpha: true, isPlanar: false, colorSpaceName: .deviceRGB,
        bytesPerRow: 0, bitsPerPixel: 0)!
    let prior = NSGraphicsContext.current
    NSGraphicsContext.current = NSGraphicsContext(bitmapImageRep: bitmap)
    draw()
    NSGraphicsContext.current = prior
    return bitmap
}

let designs: [(id: String, sample: String, draw: () -> Void)] = [
    ("signal-grid", "Chọn chế độ kết nối", signalGrid),
    ("bench-ticks", "Siết hai vít cuối", benchTicks),
    ("kraft-fibre", "Mở lớp giấy lót", kraftFibre),
    ("brushed-alloy", "Hai bề mặt cạnh nhau", brushedAlloy)
]

try fm.createDirectory(at: output.appendingPathComponent("textures"), withIntermediateDirectories: true)
let temp = fm.temporaryDirectory.appendingPathComponent(UUID().uuidString)
try fm.createDirectory(at: temp, withIntermediateDirectories: true)
defer { try? fm.removeItem(at: temp) }
var captions: [[String: String]] = []
for design in designs {
    let file = output.appendingPathComponent("textures/\(design.id).png")
    let png = bitmap(width, height, design.draw).representation(using: .png, properties: [:])!
    try png.write(to: file, options: .atomic)
    captions.append(["text": design.sample, "texture": file.path, "style": "paper"])
}

let config = temp.appendingPathComponent("captions.json")
try JSONSerialization.data(withJSONObject: captions).write(to: config)
let render = Process()
render.executableURL = URL(fileURLWithPath: "/usr/bin/swift")
render.arguments = ["-module-cache-path", temp.appendingPathComponent("modules").path,
                    root.appendingPathComponent("../../caption.swift").standardizedFileURL.path,
                    config.path, temp.path, "tri-lowtech", "540", "paper"]
try render.run()
render.waitUntilExit()
guard render.terminationStatus == 0 else { exit(render.terminationStatus) }

let inset = 28.0, cardWidth = 436.0, cardHeight = 184.0
let sheet = bitmap(948, 492) {
    fill(NSRect(x: 0, y: 0, width: 948, height: 492), color(0.094, 0.102, 0.102))
    func title(_ value: String, _ x: Double, _ y: Double, _ size: Double, _ ink: NSColor) {
        (value as NSString).draw(at: NSPoint(x: x, y: y), withAttributes: [
            .font: NSFont.systemFont(ofSize: size, weight: .medium), .foregroundColor: ink])
    }
    title("Chất liệu nhãn tri-lowtech", inset, 432, 30, .white)
    for (i, design) in designs.enumerated() {
        let x = inset + Double(i % 2) * (cardWidth + 20)
        let y = 225.0 - Double(i / 2) * (cardHeight + 17)
        let texture = NSImage(contentsOf: output.appendingPathComponent("textures/\(design.id).png"))!
        let cue = NSImage(contentsOf: temp.appendingPathComponent("caption-\(i).png"))!
        let card = NSRect(x: x, y: y, width: cardWidth, height: cardHeight)
        fill(card, color(0.17, 0.18, 0.18))
        // Raw surface above, actual paper cue below on a neutral background.
        texture.draw(in: NSRect(x: x, y: y+88, width: cardWidth, height: 96),
                     from: NSRect(x: 0, y: 48, width: width, height: 166),
                     operation: .sourceOver, fraction: 1)
        title(design.id, x+12, y+60, 14, color(0.85,0.85,0.82))
        let scale = min(1, 42 / cue.size.height, (cardWidth - 24) / cue.size.width)
        cue.draw(in: NSRect(x: x+12, y: y+10, width: cue.size.width*scale, height: cue.size.height*scale))
    }
}
try sheet.representation(using: .jpeg, properties: [.compressionFactor: 0.9])!
    .write(to: output.appendingPathComponent("texture-sheet.jpg"), options: .atomic)
