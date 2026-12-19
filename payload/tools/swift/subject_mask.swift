import Foundation
import Vision
import CoreImage
import AppKit
// usage: inst <image> <outPrefix>  -> writes <outPrefix>-<i>.png (white on black) per instance
let a = CommandLine.arguments
let url = URL(fileURLWithPath: a[1])
let ci = CIImage(contentsOf: url)!
let handler = VNImageRequestHandler(ciImage: ci)
let req = VNGenerateForegroundInstanceMaskRequest()
try handler.perform([req])
guard let obs = req.results?.first else { print("instances 0"); exit(0) }
print("instances \(obs.allInstances.count)")
let ctx = CIContext()
for i in obs.allInstances {
  let buf = try obs.generateScaledMaskForImage(forInstances: IndexSet(integer: i), from: handler)
  let m = CIImage(cvPixelBuffer: buf)
  let cg = ctx.createCGImage(m, from: m.extent)!
  let rep = NSBitmapImageRep(cgImage: cg)
  try rep.representation(using: .png, properties: [:])!.write(to: URL(fileURLWithPath: "\(a[2])-\(i).png"))
}
