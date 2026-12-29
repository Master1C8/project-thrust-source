import Foundation
import ImageIO
import Vision

struct Observation: Encodable {
    let text: String
    let confidence: Float
    let box: [Double]
}

struct Response: Encodable {
    let observations: [Observation]
    let error: String?
}

func recognize(_ path: String) throws -> [Observation] {
    let request = VNRecognizeTextRequest()
    request.revision = VNRecognizeTextRequestRevision2
    request.usesCPUOnly = true
    request.recognitionLevel = .accurate
    request.recognitionLanguages = ["en-US"]
    request.usesLanguageCorrection = false
    request.minimumTextHeight = 0.01
    let handler = VNImageRequestHandler(url: URL(fileURLWithPath: path))
    try handler.perform([request])
    return (request.results ?? []).compactMap { observation in
        guard let result = observation.topCandidates(1).first else { return nil }
        let box = observation.boundingBox
        return Observation(
            text: result.string,
            confidence: result.confidence,
            box: [box.minX, box.minY, box.width, box.height]
        )
    }
}

let encoder = JSONEncoder()
encoder.outputFormatting = [.sortedKeys]
while let path = readLine() {
    let response: Response
    do {
        response = Response(observations: try recognize(path), error: nil)
    } catch {
        response = Response(observations: [], error: error.localizedDescription)
    }
    let data = try encoder.encode(response)
    print(String(decoding: data, as: UTF8.self))
    fflush(stdout)
}
