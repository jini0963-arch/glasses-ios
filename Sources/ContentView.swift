import SwiftUI

// V0: 빌드·설치 경로 검증용 화면 (안경 기능 없음)
struct ContentView: View {
    @State private var tapCount = 0

    private var versionText: String {
        let v = Bundle.main.infoDictionary?["CFBundleShortVersionString"] as? String ?? "?"
        let b = Bundle.main.infoDictionary?["CFBundleVersion"] as? String ?? "?"
        return "v\(v) (build \(b))"
    }

    var body: some View {
        VStack(spacing: 24) {
            Image(systemName: "eyeglasses")
                .font(.system(size: 72))
                .foregroundStyle(.blue)
            Text("AI Glasses")
                .font(.largeTitle.bold())
            Text("빌드·설치 테스트 성공")
                .font(.title3)
            Text(versionText)
                .font(.footnote)
                .foregroundStyle(.secondary)
            Button("눌러보기 (\(tapCount))") {
                tapCount += 1
            }
            .buttonStyle(.borderedProminent)
        }
        .padding()
    }
}
