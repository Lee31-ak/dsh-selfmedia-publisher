import Foundation
import AppKit
import Vision

let args = CommandLine.arguments
guard args.count > 1 else { print("usage: ocr <image>"); exit(1) }
let url = URL(fileURLWithPath: args[1])
guard let data = try? Data(contentsOf: url), let image = NSImage(data: data) else {
    print("cannot load image"); exit(1)
}
let cg = image.cgImage(forProposedRect: nil, context: nil, hints: nil)!
let request = VNRecognizeTextRequest { req, err in
    guard let obs = req.results as? [VNRecognizedTextObservation] else { return }
    for o in obs {
        if let top = o.topCandidates(1).first {
            print(top.string)
        }
    }
}
request.recognitionLevel = .accurate
request.recognitionLanguages = ["zh-Hans", "en-US"]
request.usesLanguageCorrection = false
let handler = VNImageRequestHandler(cgImage: cg, options: [:])
try? handler.perform([request])
