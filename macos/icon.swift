import AppKit

let folder = URL(fileURLWithPath: CommandLine.arguments[1])
for size in [16, 32, 128, 256, 512] {
    for scale in 1...2 {
        let n = size * scale
        let bitmap = NSBitmapImageRep(bitmapDataPlanes:nil, pixelsWide:n, pixelsHigh:n,
            bitsPerSample:8, samplesPerPixel:4, hasAlpha:true, isPlanar:false,
            colorSpaceName:.deviceRGB, bytesPerRow:0, bitsPerPixel:0)!
        NSGraphicsContext.current = NSGraphicsContext(bitmapImageRep:bitmap)
        let g = NSGraphicsContext.current!.cgContext
        g.scaleBy(x:CGFloat(n)/1024, y:CGFloat(n)/1024)
        let tile = NSBezierPath(roundedRect:NSRect(x:80,y:80,width:864,height:864), xRadius:192,yRadius:192)
        NSGradient(starting:.systemIndigo, ending:.systemPurple)!.draw(in:tile,angle:-65)
        g.setStrokeColor(NSColor.white.cgColor)
        g.setLineWidth(30)
        g.setLineJoin(.round)
        g.addLines(between:[CGPoint(x:215,y:780),CGPoint(x:215,y:250),CGPoint(x:820,y:250)])
        g.strokePath()
        g.setStrokeColor(NSColor.systemYellow.cgColor)
        g.setFillColor(NSColor.systemYellow.cgColor)
        for (i,y) in [390,540,690,570,430].enumerated() {
            let x = 320+i*112
            g.fillEllipse(in:CGRect(x:x-36,y:y-36,width:72,height:72))
            g.move(to:CGPoint(x:x,y:y-89))
            g.addLine(to:CGPoint(x:x,y:y+89))
            g.strokePath()
        }
        let suffix = scale == 2 ? "@2x" : ""
        let name = "icon_\(size)x\(size)\(suffix).png"
        try bitmap.representation(using:.png,properties:[:])!.write(to:folder.appendingPathComponent(name))
    }
}
