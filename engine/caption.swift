import AppKit
import Foundation

struct Caption: Decodable {
    let text: String
    let highlight: String?
    let label: String?
    let hero: Bool?
    let style: String?
    let texture: String?
    let finish: PaperFinish?
    let subline: String?
    let backplate: Bool?
}

enum PaperFinish: String, Decodable {
    case fieldNote = "field_note"
    case signalTab = "signal_tab"
}

struct Style {
    let weight: NSFont.Weight
    let color: NSColor
    let opacity: CGFloat
}

let styles = [
    "tri-lowtech": Style(weight: .bold, color: .white, opacity: 0.86),
    "u40saphuu": Style(
        weight: .semibold,
        color: NSColor(srgbRed: 0.76, green: 0.94, blue: 1, alpha: 1),
        opacity: 0.92
    ),
    "vochongconhau": Style(
        weight: .medium,
        color: NSColor(srgbRed: 1, green: 0.96, blue: 0.87, alpha: 1),
        opacity: 0.72
    ),
]

enum CaptionError: Error {
    case invalidWidth
    case textTooLong(Int)
    case invalidTexture(Int)
    case imageUnavailable
}

enum CaptionLook: String {
    case editorial
    case marker
    case paper

    var fontName: String {
        switch self {
        case .editorial: return "AvenirNext-DemiBold"
        case .marker, .paper: return "AvenirNext-Bold"
        }
    }
}

func drawTexture(_ texture: NSImage, in rect: NSRect, opacity: CGFloat) {
    let size = texture.size
    let factor = max(rect.width / size.width, rect.height / size.height)
    let cropWidth = rect.width / factor
    let cropHeight = rect.height / factor
    let source = NSRect(x: (size.width - cropWidth) / 2, y: (size.height - cropHeight) / 2,
                        width: cropWidth, height: cropHeight)
    texture.draw(in: rect, from: source, operation: .sourceOver, fraction: opacity)
}

func drawPaper(in rect: NSRect, texture: NSImage?, scale: CGFloat, context: CGContext) {
    let s = scale
    let edge = NSBezierPath()
    edge.move(to: NSPoint(x: rect.minX, y: rect.minY + 4 * s))
    edge.line(to: NSPoint(x: rect.minX + rect.width * 0.27, y: rect.minY + s))
    edge.line(to: NSPoint(x: rect.minX + rect.width * 0.65, y: rect.minY + 3 * s))
    edge.line(to: NSPoint(x: rect.maxX - s, y: rect.minY))
    edge.line(to: NSPoint(x: rect.maxX - 3 * s, y: rect.maxY - 4 * s))
    edge.line(to: NSPoint(x: rect.minX + rect.width * 0.58, y: rect.maxY - s))
    edge.line(to: NSPoint(x: rect.minX + rect.width * 0.23, y: rect.maxY - 3 * s))
    edge.line(to: NSPoint(x: rect.minX + s, y: rect.maxY))
    edge.close()

    NSGraphicsContext.saveGraphicsState()
    edge.addClip()
    NSColor(srgbRed: 0.97, green: 0.925, blue: 0.84, alpha: 0.98).setFill()
    NSBezierPath(rect: rect).fill()
    if let texture {
        drawTexture(texture, in: rect, opacity: 0.28)
    } else {
        var state: UInt32 = 0x353D_284F
        func sample() -> CGFloat {
            state = 1_664_525 &* state &+ 1_013_904_223
            return CGFloat(state >> 8) / 16_777_216
        }
        context.setFillColor(NSColor(srgbRed: 0.31, green: 0.23, blue: 0.16, alpha: 0.12).cgColor)
        for _ in 0..<Int(rect.width * rect.height / (90 * s * s)) {
            let x = rect.minX + sample() * rect.width
            let y = rect.minY + sample() * rect.height
            context.fill(NSRect(x: x, y: y, width: (0.6 + sample()) * s, height: s))
        }
    }
    NSGraphicsContext.restoreGraphicsState()
}

func drawFieldNote(in rect: NSRect, texture: NSImage?, scale s: CGFloat, context: CGContext) {
    // A second slip peeks out beneath the uneven paper edge.
    let backing = rect.insetBy(dx: 3*s, dy: 3*s).offsetBy(dx: 2*s, dy: -2*s)
    NSColor(srgbRed: 0.69, green: 0.52, blue: 0.34, alpha: 1).setFill()
    NSBezierPath(roundedRect: backing, xRadius: 2*s, yRadius: 2*s).fill()
    let face = NSRect(x: rect.minX, y: rect.minY + 5*s, width: rect.width - 4*s, height: rect.height - 5*s)
    drawPaper(in: face, texture: texture, scale: s, context: context)
    let rust = NSColor(srgbRed: 0.65, green: 0.20, blue: 0.10, alpha: 1)
    context.setFillColor(rust.withAlphaComponent(0.63).cgColor)
    context.fill(NSRect(x: face.minX+17*s, y: face.minY+5*s, width: s, height: face.height-10*s))
    context.setFillColor(rust.cgColor)
    context.fill(NSRect(x: face.minX+7*s, y: face.midY-7*s, width: 5*s, height: 14*s))
    let baseline = NSBezierPath()
    baseline.move(to: NSPoint(x: face.minX+25*s, y: face.minY+5*s))
    baseline.line(to: NSPoint(x: face.maxX-9*s, y: face.minY+5*s))
    baseline.lineWidth = s
    rust.withAlphaComponent(0.30).setStroke()
    baseline.stroke()
}

func drawSignalTab(in r: NSRect, texture: NSImage?, scale s: CGFloat, context: CGContext, accent: NSColor) {
    let shape = NSBezierPath()
    let cut = 14*s
    shape.move(to: NSPoint(x: r.minX, y: r.maxY))
    shape.line(to: NSPoint(x: r.maxX-cut, y: r.maxY))
    shape.line(to: NSPoint(x: r.maxX, y: r.maxY-cut))
    shape.line(to: NSPoint(x: r.maxX, y: r.minY))
    shape.line(to: NSPoint(x: r.minX+cut, y: r.minY))
    shape.line(to: NSPoint(x: r.minX, y: r.minY+cut))
    shape.close()
    NSGraphicsContext.saveGraphicsState()
    shape.addClip()
    let slate = NSColor(srgbRed: 0.105, green: 0.16, blue: 0.19, alpha: 1)
    let blueBlack = NSColor(srgbRed: 0.032, green: 0.055, blue: 0.083, alpha: 1)
    NSGradient(starting: slate, ending: blueBlack)?.draw(in: r, angle: -55)
    if let texture {
        drawTexture(texture, in: r, opacity: 0.055)
    }
    shape.lineWidth = 2*s
    accent.withAlphaComponent(0.44).setStroke()
    shape.stroke()
    context.setFillColor(accent.cgColor)
    context.fill(NSRect(x: r.minX+2*s, y: r.maxY-5*s, width: 38*s, height: 4*s))
    for i in 0..<3 {
        context.fill(NSRect(x: r.maxX-CGFloat(11+6*i)*s, y: r.minY+5*s, width: 2*s, height: 5*s))
    }
    NSGraphicsContext.restoreGraphicsState()
}

func drawStyledCaption(_ caption: Caption, look: CaptionLook, index: Int, scale: CGFloat) throws -> Data {
    let cream = NSColor(srgbRed: 1, green: 0.966, blue: 0.897, alpha: 1)
    let ink = NSColor(srgbRed: 0.11, green: 0.09, blue: 0.072, alpha: 1)
    let amber = NSColor(srgbRed: 0.99, green: 0.807, blue: 0.39, alpha: 1)
    let finish = look == .paper ? caption.finish : nil
    let cyan = NSColor(srgbRed: 0.40, green: 0.95, blue: 0.91, alpha: 1)
    let paperInk = finish == .signalTab ? NSColor.white : ink
    let paragraph = NSMutableParagraphStyle()
    paragraph.lineBreakMode = .byWordWrapping
    let options: NSString.DrawingOptions = [.usesLineFragmentOrigin, .usesFontLeading]
    let maxTextWidth = 790 * scale
    var fontSize = (caption.hero == true ? 89 : 65) * scale
    var text: NSMutableAttributedString
    var bounds: NSRect
    repeat {
        let font = NSFont(name: look.fontName, size: fontSize) ?? NSFont.systemFont(ofSize: fontSize, weight: .semibold)
        text = NSMutableAttributedString(string: caption.text, attributes: [
            .font: font,
            .foregroundColor: look == .paper ? paperInk : cream,
            .paragraphStyle: paragraph,
        ])
        if look == .editorial, let subline = caption.subline {
            let size = fontSize * 0.62
            let detail = NSFont(name: "AvenirNext-Medium", size: size) ?? NSFont.systemFont(ofSize: size, weight: .medium)
            text.append(NSAttributedString(string: "\n" + subline, attributes: [
                .font: detail, .foregroundColor: cream, .paragraphStyle: paragraph,
            ]))
        }
        bounds = text.boundingRect(with: NSSize(width: maxTextWidth, height: 1200), options: options)
        if bounds.height <= fontSize * 3.8 { break }
        fontSize -= 3 * scale
    } while fontSize >= 46 * scale
    guard bounds.height <= fontSize * 3.8 else { throw CaptionError.textTooLong(index + 1) }

    let allText = NSRange(location: 0, length: text.length)
    let emphasis = caption.highlight.map { (caption.text as NSString).range(of: $0, options: .caseInsensitive) }
        ?? (look == .marker ? allText : NSRange(location: NSNotFound, length: 0))
    if emphasis.location != NSNotFound {
        if look == .marker {
            text.addAttributes([.backgroundColor: amber, .foregroundColor: ink], range: emphasis)
        } else {
            let accent = look == .paper ? NSColor(srgbRed: 0.46, green: 0.25, blue: 0.12, alpha: 1) : amber
            text.addAttribute(.foregroundColor, value: finish == .signalTab ? cyan : accent, range: emphasis)
        }
    }
    let label = caption.label.map {
        NSAttributedString(string: $0, attributes: [
            .font: NSFont.monospacedSystemFont(ofSize: 32 * scale, weight: .semibold),
            .foregroundColor: finish == .signalTab ? cyan : (look == .paper ? ink.withAlphaComponent(0.78) : amber),
            .kern: 1.0 * scale,
        ])
    }

    let paddingX = (look == .paper ? 27 : 9) * scale
    let paddingY = (look == .paper ? 16 : 10) * scale
    let labelSpace: CGFloat = label.map { ceil($0.size().height) + 5 * scale } ?? 0
    let textWidth = min(maxTextWidth, ceil(bounds.width) + 8 * scale)
    let paddedWidth: CGFloat = max(textWidth, label?.size().width ?? 0) + 2 * paddingX
    let paddedHeight: CGFloat = ceil(bounds.height) + labelSpace + 2 * paddingY
    let width = Int(ceil(paddedWidth / 2) * 2)
    let height = Int(ceil(paddedHeight / 2) * 2)
    guard width <= Int(920 * scale), let bitmap = NSBitmapImageRep(
        bitmapDataPlanes: nil, pixelsWide: width, pixelsHigh: height,
        bitsPerSample: 8, samplesPerPixel: 4, hasAlpha: true, isPlanar: false,
        colorSpaceName: .deviceRGB, bytesPerRow: 0, bitsPerPixel: 0
    ), let context = NSGraphicsContext(bitmapImageRep: bitmap) else {
        throw CaptionError.imageUnavailable
    }
    let texture: NSImage?
    if let path = caption.texture {
        guard let image = NSImage(contentsOfFile: path), image.size.width > 0, image.size.height > 0 else {
            throw CaptionError.invalidTexture(index + 1)
        }
        texture = image
    } else {
        texture = nil
    }
    NSGraphicsContext.saveGraphicsState()
    NSGraphicsContext.current = context
    let frame = NSRect(x: 0, y: 0, width: width, height: height)
    context.cgContext.clear(frame)
    if look == .paper {
        let face = frame.insetBy(dx: scale, dy: scale)
        switch finish {
        case .fieldNote: drawFieldNote(in: face, texture: texture, scale: scale, context: context.cgContext)
        case .signalTab: drawSignalTab(in: face, texture: texture, scale: scale, context: context.cgContext, accent: cyan)
        case nil: drawPaper(in: face, texture: texture, scale: scale, context: context.cgContext)
        }
    } else if look == .editorial, caption.backplate == true {
        NSColor(srgbRed: 0.07, green: 0.075, blue: 0.08, alpha: 0.82).setFill()
        NSBezierPath(roundedRect: frame, xRadius: 7 * scale, yRadius: 7 * scale).fill()
    }
    let textFrame = NSRect(x: paddingX, y: paddingY, width: textWidth, height: ceil(bounds.height))
    if look != .paper {
        let outline = NSMutableAttributedString(attributedString: text)
        outline.removeAttribute(.backgroundColor, range: allText)
        outline.addAttributes([.strokeColor: ink.withAlphaComponent(0.92), .strokeWidth: 6.0], range: allText)
        if look == .marker && emphasis.location != NSNotFound {
            outline.addAttributes([.foregroundColor: NSColor.clear, .strokeWidth: 0], range: emphasis)
        }
        outline.draw(with: textFrame, options: options)
    }
    text.draw(with: textFrame, options: options)
    label?.draw(at: NSPoint(x: paddingX, y: paddingY + ceil(bounds.height) + 5 * scale))
    NSGraphicsContext.restoreGraphicsState()
    guard let png = bitmap.representation(using: .png, properties: [:]) else {
        throw CaptionError.imageUnavailable
    }
    return png
}

func drawWorkbench(_ caption: Caption, index: Int, scale: CGFloat) throws -> Data {
    let amber = NSColor(srgbRed: 1, green: 0.83, blue: 0.28, alpha: 1)
    let charcoal = NSColor(srgbRed: 0.09, green: 0.105, blue: 0.11, alpha: 1)
    let paragraph = NSMutableParagraphStyle()
    paragraph.lineBreakMode = .byWordWrapping
    let options: NSString.DrawingOptions = [.usesLineFragmentOrigin, .usesFontLeading]
    let hero = caption.hero ?? false
    let fontSize = (hero ? 86 : 60) * scale
    let text = NSMutableAttributedString(string: caption.text, attributes: [
        .font: NSFont.systemFont(ofSize: fontSize, weight: .heavy),
        .foregroundColor: NSColor.white,
        .paragraphStyle: paragraph,
    ])
    if let highlight = caption.highlight {
        let match = (caption.text as NSString).range(of: highlight, options: .caseInsensitive)
        if match.location != NSNotFound {
            text.addAttribute(.foregroundColor, value: amber, range: match)
        }
    }
    let textBounds = text.boundingRect(with: NSSize(width: 820 * scale, height: 1000), options: options)
    guard textBounds.height <= fontSize * 2.8 else { throw CaptionError.textTooLong(index + 1) }
    let label = caption.label.map {
        NSAttributedString(string: $0, attributes: [
            .font: NSFont.monospacedSystemFont(ofSize: 34 * scale, weight: .bold),
            .foregroundColor: charcoal,
            .kern: 1.2 * scale,
        ])
    }
    let bodyPaddingX = 25 * scale
    let bodyPaddingY = 15 * scale
    let textWidth = ceil(textBounds.width) + 4 * scale
    let bodyHeight = ceil(textBounds.height) + 2 * bodyPaddingY
    let bodyWidth = textWidth + 2 * bodyPaddingX
    let labelWidth = label.map { ceil($0.size().width) + 32 * scale } ?? 0
    let labelHeight = label == nil ? 0 : 55 * scale
    let gap = label == nil ? 0 : 9 * scale
    let width = Int(ceil(max(bodyWidth, labelWidth) / 2) * 2)
    let height = Int(ceil((bodyHeight + gap + labelHeight) / 2) * 2)
    guard width <= Int(920 * scale), let bitmap = NSBitmapImageRep(
        bitmapDataPlanes: nil, pixelsWide: width, pixelsHigh: height,
        bitsPerSample: 8, samplesPerPixel: 4, hasAlpha: true, isPlanar: false,
        colorSpaceName: .deviceRGB, bytesPerRow: 0, bitsPerPixel: 0
    ), let context = NSGraphicsContext(bitmapImageRep: bitmap) else {
        throw CaptionError.imageUnavailable
    }

    NSGraphicsContext.saveGraphicsState()
    NSGraphicsContext.current = context
    context.cgContext.clear(NSRect(x: 0, y: 0, width: width, height: height))
    let body = NSRect(x: 0, y: 0, width: bodyWidth, height: bodyHeight)
    charcoal.withAlphaComponent(0.90).setFill()
    NSBezierPath(roundedRect: body, xRadius: 12 * scale, yRadius: 12 * scale).fill()
    let accent = NSRect(x: 0, y: 11 * scale, width: 5 * scale, height: bodyHeight - 22 * scale)
    amber.setFill()
    NSBezierPath(roundedRect: accent, xRadius: 2.5 * scale, yRadius: 2.5 * scale).fill()
    text.draw(with: NSRect(x: bodyPaddingX, y: bodyPaddingY, width: textWidth,
                           height: ceil(textBounds.height)), options: options)
    if let label {
        let badge = NSRect(x: 0, y: bodyHeight + gap, width: labelWidth, height: labelHeight)
        amber.setFill()
        NSBezierPath(roundedRect: badge, xRadius: 8 * scale, yRadius: 8 * scale).fill()
        label.draw(at: NSPoint(x: 16 * scale, y: badge.midY - label.size().height / 2))
    }
    NSGraphicsContext.restoreGraphicsState()
    guard let data = bitmap.representation(using: .png, properties: [:]) else {
        throw CaptionError.imageUnavailable
    }
    return data
}

func drawCaptions() throws {
    let arguments = CommandLine.arguments
    let json = URL(fileURLWithPath: arguments[1])
    let directory = URL(fileURLWithPath: arguments[2], isDirectory: true)
    let style = styles[arguments[3]] ?? Style(weight: .semibold, color: .white, opacity: 0.86)
    guard let width = Int(arguments[4]), width > 0 else {
        throw CaptionError.invalidWidth
    }
    let scale = CGFloat(width) / 1080
    let maxTextWidth = CGFloat(width) * 0.76
    let radius = 14 * scale
    let paragraph = NSMutableParagraphStyle()
    paragraph.alignment = .center
    paragraph.lineBreakMode = .byWordWrapping
    let options: NSString.DrawingOptions = [.usesLineFragmentOrigin, .usesFontLeading]
    let highlightColor = NSColor(srgbRed: 1, green: 0.85, blue: 0.26, alpha: 1)
    let captions = try JSONDecoder().decode([Caption].self, from: Data(contentsOf: json))

    for (index, caption) in captions.enumerated() {
        let output = directory.appendingPathComponent("caption-\(index).png")
        let styleName = caption.style ?? arguments[5]
        if styleName == "workbench" {
            try drawWorkbench(caption, index: index, scale: scale).write(to: output)
            continue
        }
        if let look = CaptionLook(rawValue: styleName) {
            try drawStyledCaption(caption, look: look, index: index, scale: scale).write(to: output)
            continue
        }
        let pop = styleName == "pop"
        let padding = (pop ? 23 : 18) * scale
        var fontSize = (pop ? 76 : 57) * scale
        var text: NSAttributedString
        var bounds: NSRect
        repeat {
            let styledText = NSMutableAttributedString(string: caption.text, attributes: [
                .font: NSFont.systemFont(ofSize: fontSize, weight: pop ? .heavy : style.weight),
                .foregroundColor: pop ? .white : style.color,
                .paragraphStyle: paragraph,
            ])
            if pop {
                if let highlight = caption.highlight {
                    let match = (caption.text as NSString).range(of: highlight, options: .caseInsensitive)
                    if match.location != NSNotFound {
                        styledText.addAttribute(.foregroundColor, value: highlightColor, range: match)
                    }
                }
            }
            text = styledText
            bounds = text.boundingRect(
                with: NSSize(width: maxTextWidth, height: 1000),
                options: options
            )
            if bounds.height <= fontSize * 3.5 { break }
            fontSize -= 3 * scale
        } while fontSize >= 39 * scale
        guard bounds.height <= fontSize * 3.5 else { throw CaptionError.textTooLong(index + 1) }

        let boxWidth = Int(ceil((maxTextWidth + padding * 2) / 2) * 2)
        let boxHeight = Int(ceil((bounds.height + padding * 2) / 2) * 2)
        guard let bitmap = NSBitmapImageRep(
            bitmapDataPlanes: nil,
            pixelsWide: boxWidth, pixelsHigh: boxHeight, bitsPerSample: 8, samplesPerPixel: 4,
            hasAlpha: true, isPlanar: false, colorSpaceName: .deviceRGB, bytesPerRow: 0, bitsPerPixel: 0
        ), let context = NSGraphicsContext(bitmapImageRep: bitmap) else {
            throw CaptionError.imageUnavailable
        }
        NSGraphicsContext.saveGraphicsState()
        NSGraphicsContext.current = context
        let frame = NSRect(x: 0, y: 0, width: boxWidth, height: boxHeight)
        context.cgContext.clear(frame)
        if !pop {
            NSColor.black.withAlphaComponent(style.opacity).setFill()
            let pillWidth = min(CGFloat(boxWidth), ceil(bounds.width) + padding * 2)
            let pill = NSRect(x: (CGFloat(boxWidth) - pillWidth) / 2, y: 0,
                              width: pillWidth, height: CGFloat(boxHeight))
            NSBezierPath(roundedRect: pill, xRadius: radius, yRadius: radius).fill()
        }
        let textFrame = NSRect(x: padding, y: padding, width: maxTextWidth, height: ceil(bounds.height))
        if pop {
            let outline = NSMutableAttributedString(attributedString: text)
            outline.addAttributes([
                .strokeColor: NSColor(srgbRed: 0.08, green: 0.07, blue: 0.06, alpha: 1),
                .strokeWidth: 8.0,
            ], range: NSRange(location: 0, length: outline.length))
            outline.draw(with: textFrame, options: options)
        }
        text.draw(with: textFrame, options: options)
        NSGraphicsContext.restoreGraphicsState()
        guard let png = bitmap.representation(using: .png, properties: [:]) else {
            throw CaptionError.imageUnavailable
        }
        try png.write(to: output)
    }
}

do {
    try drawCaptions()
} catch {
    FileHandle.standardError.write(Data("Không vẽ được phụ đề (\(error)).\n".utf8))
    exit(1)
}
