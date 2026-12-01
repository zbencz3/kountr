import Foundation

/// One line in the What's New screen.
///
/// Entries live in `Kount/Resources/WhatsNew.json`, newest first. Adding one is the whole job of
/// announcing a change: no code changes. `issue` is the GitHub issue the change came from, when
/// there is one.
struct WhatsNewEntry: Codable, Equatable, Identifiable {
    /// Calendar day in `yyyy-MM-dd`.
    let date: String
    let title: String
    let detail: String
    var issue: Int?

    var id: String { "\(date)|\(title)" }

    /// The day as a date at midnight UTC, or nil when `date` is not a real calendar day.
    var day: Date? { WhatsNew.dayFormat.date(from: date) }
}

enum WhatsNew {
    static let maxTitleLength = 60
    static let maxDetailLength = 200

    /// Why an entry cannot be shown.
    enum Problem: Error, Equatable {
        case unreadable(String)
        case badDate(title: String, date: String)
        case emptyText(date: String)
        case tooLong(title: String)
        case duplicate(title: String)
        case notNewestFirst(title: String)
    }

    static let dayFormat: DateFormatter = {
        let formatter = DateFormatter()
        formatter.calendar = Calendar(identifier: .gregorian)
        formatter.locale = Locale(identifier: "en_US_POSIX")
        formatter.timeZone = TimeZone(identifier: "UTC")
        formatter.dateFormat = "yyyy-MM-dd"
        formatter.isLenient = false
        return formatter
    }()

    /// Decode entries and check every one. Throws the first problem found, so a bad entry fails
    /// the tests instead of reaching a tester's phone.
    static func entries(from data: Data) throws -> [WhatsNewEntry] {
        let decoded: [WhatsNewEntry]
        do {
            decoded = try JSONDecoder().decode([WhatsNewEntry].self, from: data)
        } catch {
            throw Problem.unreadable(String(describing: error))
        }
        var seen = Set<String>()
        var previousDay: Date?
        for entry in decoded {
            let title = entry.title.trimmingCharacters(in: .whitespacesAndNewlines)
            let detail = entry.detail.trimmingCharacters(in: .whitespacesAndNewlines)
            guard !title.isEmpty, !detail.isEmpty else { throw Problem.emptyText(date: entry.date) }
            guard let day = entry.day, dayFormat.string(from: day) == entry.date else {
                throw Problem.badDate(title: entry.title, date: entry.date)
            }
            guard entry.title.count <= maxTitleLength, entry.detail.count <= maxDetailLength else {
                throw Problem.tooLong(title: entry.title)
            }
            guard seen.insert(entry.id).inserted else { throw Problem.duplicate(title: entry.title) }
            if let previousDay, day > previousDay { throw Problem.notNewestFirst(title: entry.title) }
            previousDay = day
        }
        return decoded
    }

    /// The entries shipped in the app. Empty when the file is missing or invalid; the unit tests
    /// make sure that cannot happen in a released build.
    static func bundled(in bundle: Bundle = .main) -> [WhatsNewEntry] {
        guard let url = bundle.url(forResource: "WhatsNew", withExtension: "json"),
              let data = try? Data(contentsOf: url),
              let entries = try? entries(from: data) else { return [] }
        return entries
    }

    /// "1 December 2026" in the user's language, or the raw text when the day cannot be read.
    static func displayDate(_ entry: WhatsNewEntry, locale: Locale = .current) -> String {
        guard let day = entry.day else { return entry.date }
        var style = Date.FormatStyle(date: .long, time: .omitted)
        style.locale = locale
        style.timeZone = TimeZone(identifier: "UTC") ?? .gmt
        return day.formatted(style)
    }
}
