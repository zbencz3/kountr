import Foundation

/// One line in the What's New screen.
///
/// Every entry is its own small file in `Kount/Resources/WhatsNew/`, named
/// `<date>-issue-<number>.json` when the change came from a GitHub issue and `<date>-<slug>.json`
/// when it did not. Adding a file is the whole job of announcing a change: no code changes, and two
/// changes made at the same time never touch the same file.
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
    static let fileExtension = "json"
    /// A slug is lower-case words joined by hyphens: `release-pipeline`.
    static let slugLength = 3...40

    /// Why an entry cannot be shown.
    enum Problem: Error, Equatable {
        case unreadable(String)
        case badDate(title: String, date: String)
        case emptyText(date: String)
        case tooLong(title: String)
        case duplicate(title: String)
        case notNewestFirst(title: String)
        /// The file's name is not `<date>-issue-<number>.json` or `<date>-<slug>.json`.
        case badFileName(String)
        /// The file's name says one thing (a date, an issue number) and the entry inside another.
        case nameDisagrees(file: String)
    }

    /// What a file's name says about its entry.
    struct FileName: Equatable {
        let date: String
        /// The issue number for `<date>-issue-<number>`, nil for a slug.
        let issue: Int?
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

    // MARK: One file

    /// Read a file's name. Nil when it does not follow the rule; such a file is not an entry.
    static func fileName(_ name: String) -> FileName? {
        let suffix = "." + fileExtension
        guard name.hasSuffix(suffix) else { return nil }
        let stem = name.dropLast(suffix.count)
        // "2026-12-02" is ten characters, then a hyphen, then the issue or the slug.
        guard stem.count > 11, stem.dropFirst(10).first == "-" else { return nil }
        let date = String(stem.prefix(10))
        guard let day = dayFormat.date(from: date), dayFormat.string(from: day) == date else { return nil }
        let tag = String(stem.dropFirst(11))
        let issuePrefix = "issue-"
        if tag.hasPrefix(issuePrefix) {
            // Anything that starts like an issue must be one: "issue-abc" is not a slug.
            let digits = tag.dropFirst(issuePrefix.count)
            guard !digits.isEmpty, digits.first != "0", digits.allSatisfy({ $0.isASCII && $0.isNumber }),
                  let number = Int(digits) else { return nil }
            return FileName(date: date, issue: number)
        }
        let words = tag.split(separator: "-", omittingEmptySubsequences: false)
        let plain = words.allSatisfy { word in
            !word.isEmpty && word.allSatisfy { $0.isASCII && ($0.isLowercase || $0.isNumber) }
        }
        guard plain, slugLength.contains(tag.count) else { return nil }
        return FileName(date: date, issue: nil)
    }

    /// Decode one entry and check it. Throws the first problem found, so a bad entry fails the tests
    /// instead of reaching a tester's phone.
    static func entry(from data: Data) throws -> WhatsNewEntry {
        let entry: WhatsNewEntry
        do {
            entry = try JSONDecoder().decode(WhatsNewEntry.self, from: data)
        } catch {
            throw Problem.unreadable(String(describing: error))
        }
        try check(entry)
        return entry
    }

    /// Decode the entry in a file and make sure the file's name tells the truth about it.
    static func entry(from data: Data, named name: String) throws -> WhatsNewEntry {
        guard let expected = fileName(name) else { throw Problem.badFileName(name) }
        let entry = try entry(from: data)
        guard entry.date == expected.date, entry.issue == expected.issue else {
            throw Problem.nameDisagrees(file: name)
        }
        return entry
    }

    private static func check(_ entry: WhatsNewEntry) throws {
        let title = entry.title.trimmingCharacters(in: .whitespacesAndNewlines)
        let detail = entry.detail.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !title.isEmpty, !detail.isEmpty else { throw Problem.emptyText(date: entry.date) }
        guard let day = entry.day, dayFormat.string(from: day) == entry.date else {
            throw Problem.badDate(title: entry.title, date: entry.date)
        }
        guard entry.title.count <= maxTitleLength, entry.detail.count <= maxDetailLength else {
            throw Problem.tooLong(title: entry.title)
        }
    }

    // MARK: All of them

    /// Check a list as it will be shown: every entry valid, none twice, newest first.
    static func checked(_ entries: [WhatsNewEntry]) throws -> [WhatsNewEntry] {
        var seen = Set<String>()
        var previousDay: Date?
        for entry in entries {
            try check(entry)
            guard seen.insert(entry.id).inserted else { throw Problem.duplicate(title: entry.title) }
            guard let day = entry.day else { throw Problem.badDate(title: entry.title, date: entry.date) }
            if let previousDay, day > previousDay { throw Problem.notNewestFirst(title: entry.title) }
            previousDay = day
        }
        return entries
    }

    /// The entries in a set of files (name to contents), in the order they are shown.
    ///
    /// Newest day first. On the same day, changes that came from an issue come first, the higher
    /// issue number first; then the others, by file name from Z to A. The order depends only on the
    /// files, never on the order they were read in.
    static func entries(fromFiles files: [String: Data]) throws -> [WhatsNewEntry] {
        let named = try files.map { name, data in (name: name, entry: try entry(from: data, named: name)) }
        let ordered = named.sorted { first, second in
            if first.entry.date != second.entry.date { return first.entry.date > second.entry.date }
            switch (first.entry.issue, second.entry.issue) {
            case let (a?, b?) where a != b: return a > b
            case (_?, nil): return true
            case (nil, _?): return false
            default: return first.name > second.name
            }
        }
        return try checked(ordered.map(\.entry))
    }

    /// The entry files shipped in a bundle: name to contents. Other JSON files are not touched.
    static func files(in bundle: Bundle = .main) -> [String: Data] {
        let urls = bundle.urls(forResourcesWithExtension: fileExtension, subdirectory: nil) ?? []
        var files: [String: Data] = [:]
        for url in urls where fileName(url.lastPathComponent) != nil {
            if let data = try? Data(contentsOf: url) { files[url.lastPathComponent] = data }
        }
        return files
    }

    /// The entries shipped in the app. Empty when there are none or one is invalid; the unit tests
    /// make sure that cannot happen in a released build.
    static func bundled(in bundle: Bundle = .main) -> [WhatsNewEntry] {
        (try? entries(fromFiles: files(in: bundle))) ?? []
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
