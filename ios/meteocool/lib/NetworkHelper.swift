import UIKit

class NetworkHelper {
    static let apiURL = URL(string: "https://meteocool.com/")!

    static func createRequest(dst: String, method: String) -> URLRequest? {
        var request = URLRequest(url: URL(string: dst, relativeTo: apiURL)!)
        request.httpMethod = method
        return request
    }

    static func createJSONPostRequest(dst: String, dictionary: [String: Any]) -> URLRequest? {
        let json = try! JSONSerialization.data(withJSONObject: dictionary)
        var request = createRequest(dst: dst, method: "POST")
        request?.httpBody = json
        request?.setValue("application/json", forHTTPHeaderField: "Content-Type")

        return request
    }

    static func checkResponse(data: Data?, response: URLResponse?, error: Error?) {
        guard let data = data, error == nil else {
            NSLog("Network request failed")
            return
        }

        if let httpStatus = response as? HTTPURLResponse, httpStatus.statusCode != 200 {
            NSLog("HTTP error \(httpStatus.statusCode)")
            return
        }
        if let json = try? JSONSerialization.jsonObject(with: data) as? [String: Any], json["error"] is String {
            NSLog("Server reported an error")
        }
    }
}
