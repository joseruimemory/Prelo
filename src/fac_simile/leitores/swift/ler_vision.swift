// The Apple Vision reader of fac-simile: reads each image and prints one JSON line per image,
// {"img": …, "linhas": [{"t": text, "c": confidence, "bbox": [x0, y0, x1, y1]}]}, with the boxes in fractions of the
// image and the origin at the top left. Usage: ler_vision <image> [<image> …]
// Languages: FACSIMILE_VISION_LINGUAS (comma-separated, default "pt-PT,pt-BR"); language correction on by default,
// off with FACSIMILE_VISION_CORRECCAO=0.
import AppKit
import Foundation
import Vision

let env = ProcessInfo.processInfo.environment
let linguas = (env["FACSIMILE_VISION_LINGUAS"] ?? "pt-PT,pt-BR").split(separator: ",").map { String($0) }
let correccao = env["FACSIMILE_VISION_CORRECCAO"] != "0"

for caminho in CommandLine.arguments.dropFirst() {
    guard let img = NSImage(contentsOfFile: caminho),
          let cg = img.cgImage(forProposedRect: nil, context: nil, hints: nil) else {
        print("{\"img\":\"\(caminho)\",\"erro\":\"could not open\"}"); continue
    }
    let pedido = VNRecognizeTextRequest()
    pedido.recognitionLevel = .accurate
    pedido.recognitionLanguages = linguas
    pedido.usesLanguageCorrection = correccao
    pedido.minimumTextHeight = 0.004
    let h = VNImageRequestHandler(cgImage: cg, options: [:])
    try? h.perform([pedido])
    var linhas: [[String: Any]] = []
    for o in pedido.results ?? [] {
        guard let c = o.topCandidates(1).first else { continue }
        let b = o.boundingBox   // origin at the bottom left
        linhas.append(["t": c.string, "c": c.confidence, "bbox": [b.minX, 1 - b.maxY, b.maxX, 1 - b.minY]])
    }
    let d: [String: Any] = ["img": caminho, "linhas": linhas]
    if let j = try? JSONSerialization.data(withJSONObject: d), let s = String(data: j, encoding: .utf8) { print(s) }
}
