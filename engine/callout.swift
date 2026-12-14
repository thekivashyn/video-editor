import CoreGraphics
import Foundation
import ImageIO
import UniformTypeIdentifiers

struct Point: Decodable {
    let x: Double
    let y: Double

    func pixel(in canvas: CGSize) -> CGPoint {
        CGPoint(x: x * canvas.width, y: y * canvas.height)
    }
}

struct Target: Decodable {
    let at: Double
    let x: Double
    let y: Double

    var point: Point { Point(x: x, y: y) }
}

struct VisibleRange: Decodable {
    let start: Double
    let end: Double
}

struct Pointer: Decodable {
    let points: [Target]
    let tip: String
    let color: String
    let reveal: Double
    let via: Point?
    let visible_ranges: [VisibleRange]?

    func target(at time: Double, in canvas: CGSize) -> CGPoint? {
        let samples: ArraySlice<Target>
        if let ranges = visible_ranges {
            // Frame times and JSON times can differ by a fraction of a microsecond.
            let frameTime = time + 0.0000005
            guard let range = ranges.first(where: { $0.start <= frameTime && frameTime < $0.end }),
                  let first = points.firstIndex(where: { $0.at >= range.start }) else { return nil }
            samples = points[first...].prefix(while: { $0.at < range.end })
        } else {
            samples = points[...]
        }
        guard let first = samples.first else { return nil }
        guard time > first.at else { return first.point.pixel(in: canvas) }

        var previous = first
        for next in samples.dropFirst() {
            if time <= next.at {
                let progress = (time - previous.at) / (next.at - previous.at)
                return interpolate(previous.point.pixel(in: canvas), next.point.pixel(in: canvas), progress)
            }
            previous = next
        }
        return previous.point.pixel(in: canvas)
    }
}

struct Caption: Decodable {
    let start: Double
    let end: Double
    let x: Double?
    let y: Double?
    let style: String
    let motion: String
    let motion_duration: Double
    let first_frame: Int?
    let last_frame: Int?
    let pointer: Pointer?

    func labelRect(at elapsed: Double, size: CGSize, in canvas: CGSize) -> CGRect {
        let leftStyles: Set<String> = ["workbench", "editorial", "marker", "paper"]
        var left = (canvas.width - size.width) / 2
        if let x {
            left = min(pixel(x * canvas.width), canvas.width - size.width - pixel(0.04 * canvas.width))
        } else if leftStyles.contains(style) {
            left = pixel(canvas.width * 0.07)
        }

        var top = pixel(canvas.height * (y ?? 0.8)) - size.height
        let progress = unit(elapsed / motion_duration)
        let easing = pow(1 - progress, 3)
        switch motion {
        case "rise": top += pixel(canvas.height * 0.012) * easing
        case "slide": left -= pixel(canvas.width * 0.023) * easing
        case "spring": top += pixel(canvas.height * 0.021) * easing * cos(11 * progress)
        default: break
        }
        return CGRect(x: left, y: top, width: size.width, height: size.height)
    }

    func opacity(at elapsed: Double, fps: Double) -> Double {
        let length = end - start
        guard motion == "fade", length >= 3 / fps else { return 1 }
        let fade = min(motion_duration, length / 2)
        return unit(min(elapsed, length - elapsed) / fade)
    }
}

enum CalloutError: Error {
    case invalidArguments
    case invalidCue(Int)
    case invalidLabel(Int)
    case frameUnavailable
}

func pixel(_ value: CGFloat) -> CGFloat { value.rounded(.toNearestOrEven) }
func unit(_ value: Double) -> Double { min(1, max(0, value)) }

func interpolate(_ first: CGPoint, _ last: CGPoint, _ ratio: CGFloat) -> CGPoint {
    CGPoint(x: first.x + (last.x - first.x) * ratio, y: first.y + (last.y - first.y) * ratio)
}

func distance(_ first: CGPoint, _ last: CGPoint) -> CGFloat {
    hypot(last.x - first.x, last.y - first.y)
}

func devicePoint(_ point: CGPoint, height: CGFloat) -> CGPoint {
    CGPoint(x: point.x, y: height - point.y)
}

func labelAnchor(_ label: CGRect, toward point: CGPoint) -> CGPoint {
    let center = CGPoint(x: label.midX, y: label.midY)
    let dx = abs(point.x - center.x), dy = abs(point.y - center.y)
    let widthRatio = dx == 0 ? CGFloat.infinity : label.width / (2 * dx)
    let heightRatio = dy == 0 ? CGFloat.infinity : label.height / (2 * dy)
    return interpolate(center, point, min(widthRatio, heightRatio))
}

func leaderRoute(from label: CGRect, toward target: CGPoint, via: CGPoint?) -> [CGPoint] {
    guard !label.contains(target) else { return [] }
    if let via, !label.contains(via), distance(via, target) >= 1 {
        return [labelAnchor(label, toward: via), via, target]
    }
    return [labelAnchor(label, toward: target), target]
}

func revealedRoute(_ points: [CGPoint], progress: Double) -> [CGPoint] {
    guard let first = points.first, progress > 0 else { return [] }
    if progress >= 1 { return points }
    let segments = zip(points, points.dropFirst()).map { distance($0.0, $0.1) }
    var visible = segments.reduce(0, +) * progress
    var fragment = [first]
    for (index, length) in segments.enumerated() where length > 0 {
        let end = points[index + 1]
        if visible <= length {
            fragment.append(interpolate(points[index], end, visible / length))
            break
        }
        fragment.append(end)
        visible -= length
    }
    return fragment
}

let lineShadow = CGColor(srgbRed: 0.06, green: 0.055, blue: 0.05, alpha: 0.84)

func paintLine(_ points: [CGPoint], color: CGColor, scale: CGFloat, height: CGFloat, in context: CGContext) {
    guard points.count > 1, let first = points.first else { return }
    let path = CGMutablePath()
    path.move(to: devicePoint(first, height: height))
    for point in points.dropFirst() { path.addLine(to: devicePoint(point, height: height)) }
    context.setLineCap(.round)
    context.setLineJoin(.round)
    context.setStrokeColor(lineShadow)
    context.setLineWidth(5 * scale)
    context.addPath(path)
    context.strokePath()
    context.setStrokeColor(color)
    context.setLineWidth(2.6 * scale)
    context.addPath(path)
    context.strokePath()
}

func paintTip(_ tip: String, from previous: CGPoint, to target: CGPoint, color: CGColor,
              scale: CGFloat, height: CGFloat, in context: CGContext) {
    if tip == "arrow" {
        let length = distance(previous, target)
        guard length > 0 else { return }
        let dx = (target.x - previous.x) / length, dy = (target.y - previous.y) / length
        let behind = CGPoint(x: target.x - dx * 12 * scale, y: target.y - dy * 12 * scale)
        let wing = 5.5 * scale
        paintLine([CGPoint(x: behind.x - dy * wing, y: behind.y + dx * wing), target,
                   CGPoint(x: behind.x + dy * wing, y: behind.y - dx * wing)],
                  color: color, scale: scale, height: height, in: context)
    } else {
        let center = devicePoint(target, height: height)
        let radius = 5.3 * scale
        let dot = CGRect(x: center.x - radius, y: center.y - radius, width: radius * 2, height: radius * 2)
        context.setFillColor(lineShadow)
        context.fillEllipse(in: dot)
        context.setFillColor(color)
        context.fillEllipse(in: dot.insetBy(dx: 2 * scale, dy: 2 * scale))
    }
}

struct CalloutFrame: Equatable {
    let labelRect: CGRect
    let alpha: Double
    let route: [CGPoint]
    let progress: Double

    init(cue: Caption, pointer: Pointer, labelSize: CGSize, canvas: CGSize, time: Double, fps: Double) {
        let elapsed = time - cue.start
        labelRect = cue.labelRect(at: elapsed, size: labelSize, in: canvas)
        alpha = cue.opacity(at: elapsed, fps: fps)
        if let target = pointer.target(at: elapsed, in: canvas) {
            route = leaderRoute(from: labelRect, toward: target, via: pointer.via?.pixel(in: canvas))
        } else {
            route = []
        }
        if route.isEmpty {
            progress = 0
        } else if pointer.reveal > 0 {
            progress = 1 - pow(1 - unit(elapsed / pointer.reveal), 3)
        } else {
            progress = 1
        }
    }
}

func renderFrame(_ frame: CalloutFrame, pointer: Pointer, color: CGColor, label: CGImage,
                 to output: URL, canvas: CGSize) throws {
    guard let context = CGContext(data: nil, width: Int(canvas.width), height: Int(canvas.height),
                                  bitsPerComponent: 8, bytesPerRow: 0, space: CGColorSpace(name: CGColorSpace.sRGB)!,
                                  bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue) else {
        throw CalloutError.frameUnavailable
    }
    context.clear(CGRect(origin: .zero, size: canvas))
    context.setAlpha(frame.alpha)
    context.beginTransparencyLayer(auxiliaryInfo: nil)
    if let target = frame.route.last {
        let route = frame.route
        let scale = min(canvas.width, canvas.height) / 1080
        paintLine(revealedRoute(route, progress: frame.progress), color: color, scale: scale, height: canvas.height, in: context)
        if frame.progress >= 1, route.count > 1 {
            paintTip(pointer.tip, from: route[route.count - 2], to: target,
                     color: color, scale: scale, height: canvas.height, in: context)
        }
    }
    // PNG draws upright in Core Graphics. Convert the rect origin from top-left to bottom-left.
    let rect = frame.labelRect
    context.draw(label, in: CGRect(x: rect.minX, y: canvas.height - rect.maxY, width: rect.width, height: rect.height))
    context.endTransparencyLayer()

    guard let image = context.makeImage(),
          let destination = CGImageDestinationCreateWithURL(output as CFURL, UTType.png.identifier as CFString, 1, nil) else {
        throw CalloutError.frameUnavailable
    }
    CGImageDestinationAddImage(destination, image, nil)
    guard CGImageDestinationFinalize(destination) else { throw CalloutError.frameUnavailable }
}

func renderCallouts() throws {
    let args = CommandLine.arguments
    guard args.count == 6, let width = Int(args[3]), let height = Int(args[4]), let fps = Double(args[5]),
          width > 0, height > 0, fps > 0 else { throw CalloutError.invalidArguments }
    let canvas = CGSize(width: width, height: height)
    let directory = URL(fileURLWithPath: args[2], isDirectory: true)
    let captions = try JSONDecoder().decode([Caption].self, from: Data(contentsOf: URL(fileURLWithPath: args[1])))

    for (index, cue) in captions.enumerated() {
        guard let pointer = cue.pointer else { continue }
        guard let first = cue.first_frame, let last = cue.last_frame, first <= last, !pointer.points.isEmpty,
              pointer.color.count == 7, pointer.color.first == "#", let rgb = UInt32(pointer.color.dropFirst(), radix: 16) else {
            throw CalloutError.invalidCue(index + 1)
        }
        let color = CGColor(srgbRed: CGFloat((rgb >> 16) & 255) / 255,
                            green: CGFloat((rgb >> 8) & 255) / 255, blue: CGFloat(rgb & 255) / 255, alpha: 1)
        let url = directory.appendingPathComponent("caption-\(index).png")
        guard let source = CGImageSourceCreateWithURL(url as CFURL, nil), let label = CGImageSourceCreateImageAtIndex(source, 0, nil) else {
            throw CalloutError.invalidLabel(index + 1)
        }
        let labelSize = CGSize(width: label.width, height: label.height)
        let files = FileManager.default
        var previous: (drawing: CalloutFrame, file: URL)?
        for frame in first..<last {
            let name = String(format: "callout-%d-%05d.png", index, frame - first)
            let output = directory.appendingPathComponent(name)
            try autoreleasepool {
                let drawing = CalloutFrame(cue: cue, pointer: pointer, labelSize: labelSize,
                                           canvas: canvas, time: Double(frame) / fps, fps: fps)
                // A previous render in this directory may have linked several frame names.
                var isDirectory: ObjCBool = false
                if files.fileExists(atPath: output.path, isDirectory: &isDirectory) {
                    guard !isDirectory.boolValue else { throw CalloutError.frameUnavailable }
                    try files.removeItem(at: output)
                }
                if let previous, drawing == previous.drawing {
                    do { try files.linkItem(at: previous.file, to: output) }
                    catch { try files.copyItem(at: previous.file, to: output) }
                } else {
                    try renderFrame(drawing, pointer: pointer, color: color, label: label, to: output, canvas: canvas)
                    previous = (drawing, output)
                }
            }
        }
    }
}

do {
    try renderCallouts()
} catch {
    FileHandle.standardError.write(Data("Không vẽ được đường dẫn chú thích (\(error)).\n".utf8))
    exit(1)
}
