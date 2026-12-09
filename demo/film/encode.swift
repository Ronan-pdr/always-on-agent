// Encode frames/*.jpg (25 fps, 1920x1080) + mix.m4a into an H.264/AAC MP4 with AVFoundation only.
// usage: swift encode.swift <frames dir> <audio.m4a> <out.mp4>
import AVFoundation
import AppKit

let args = CommandLine.arguments
let framesDir = URL(fileURLWithPath: args[1]), audioURL = URL(fileURLWithPath: args[2]), outURL = URL(fileURLWithPath: args[3])
let videoOnly = outURL.deletingPathExtension().appendingPathExtension("video.mp4")
let fps: Int32 = 25, W = 1920, H = 1080
try? FileManager.default.removeItem(at: videoOnly); try? FileManager.default.removeItem(at: outURL)

let frames = try FileManager.default.contentsOfDirectory(atPath: framesDir.path).filter { $0.hasSuffix(".jpg") }.sorted()
let writer = try AVAssetWriter(outputURL: videoOnly, fileType: .mp4)
let input = AVAssetWriterInput(mediaType: .video, outputSettings: [
  AVVideoCodecKey: AVVideoCodecType.h264, AVVideoWidthKey: W, AVVideoHeightKey: H,
  AVVideoCompressionPropertiesKey: [AVVideoAverageBitRateKey: 8_000_000, AVVideoProfileLevelKey: AVVideoProfileLevelH264HighAutoLevel]])
input.expectsMediaDataInRealTime = false
let adaptor = AVAssetWriterInputPixelBufferAdaptor(assetWriterInput: input, sourcePixelBufferAttributes: [
  kCVPixelBufferPixelFormatTypeKey as String: kCVPixelFormatType_32ARGB, kCVPixelBufferWidthKey as String: W, kCVPixelBufferHeightKey as String: H])
writer.add(input); writer.startWriting(); writer.startSession(atSourceTime: .zero)

for (i, name) in frames.enumerated() {
  autoreleasepool {
    while !input.isReadyForMoreMediaData { Thread.sleep(forTimeInterval: 0.002) }
    guard let img = NSImage(contentsOf: framesDir.appendingPathComponent(name)),
          let cg = img.cgImage(forProposedRect: nil, context: nil, hints: nil) else { fatalError("bad frame \(name)") }
    var pb: CVPixelBuffer?
    CVPixelBufferPoolCreatePixelBuffer(nil, adaptor.pixelBufferPool!, &pb)
    CVPixelBufferLockBaseAddress(pb!, [])
    let ctx = CGContext(data: CVPixelBufferGetBaseAddress(pb!), width: W, height: H, bitsPerComponent: 8,
                        bytesPerRow: CVPixelBufferGetBytesPerRow(pb!), space: CGColorSpaceCreateDeviceRGB(),
                        bitmapInfo: CGImageAlphaInfo.noneSkipFirst.rawValue)!
    ctx.draw(cg, in: CGRect(x: 0, y: 0, width: W, height: H))
    CVPixelBufferUnlockBaseAddress(pb!, [])
    adaptor.append(pb!, withPresentationTime: CMTime(value: CMTimeValue(i), timescale: fps))
  }
}
input.markAsFinished()
let sem = DispatchSemaphore(value: 0)
writer.finishWriting { sem.signal() }; sem.wait()
guard writer.status == .completed else { fatalError("video write failed: \(String(describing: writer.error))") }

// Mux audio
let comp = AVMutableComposition()
let vAsset = AVURLAsset(url: videoOnly), aAsset = AVURLAsset(url: audioURL)
let vTrack = vAsset.tracks(withMediaType: .video)[0], aTrack = aAsset.tracks(withMediaType: .audio)[0]
let range = CMTimeRange(start: .zero, duration: vAsset.duration)
try comp.addMutableTrack(withMediaType: .video, preferredTrackID: kCMPersistentTrackID_Invalid)!.insertTimeRange(range, of: vTrack, at: .zero)
try comp.addMutableTrack(withMediaType: .audio, preferredTrackID: kCMPersistentTrackID_Invalid)!
  .insertTimeRange(CMTimeRange(start: .zero, duration: min(aAsset.duration, vAsset.duration)), of: aTrack, at: .zero)
let export = AVAssetExportSession(asset: comp, presetName: AVAssetExportPresetPassthrough)!
export.outputURL = outURL; export.outputFileType = .mp4
export.exportAsynchronously { sem.signal() }; sem.wait()
guard export.status == .completed else { fatalError("export failed: \(String(describing: export.error))") }
try? FileManager.default.removeItem(at: videoOnly)
print("ok \(frames.count) frames → \(outURL.path) (\(CMTimeGetSeconds(vAsset.duration)) s)")
