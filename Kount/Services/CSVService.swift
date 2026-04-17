import Foundation

struct CSVImportResult: Equatable {
    let name: String
    let subtitle: String?
    let iconName: String?
    let colorHex: String?
    let timestamps: [Date]
}

enum CSVService {
    enum ImportError: Error {
        case empty
        case missingNameColumn
        case invalidRow(Int)
    }

    private static func makeISOFormatter(fractional: Bool) -> ISO8601DateFormatter {
        let f = ISO8601DateFormatter()
        f.formatOptions = fractional ? [.withInternetDateTime, .withFractionalSeconds] : [.withInternetDateTime]
        return f
    }

    // MARK: - Export

    static func export(events: [TrackedEvent]) -> Data {
        var rows: [[String]] = [["event_name", "event_subtitle", "event_icon", "event_color", "occurrence_timestamp"]]
        for event in events.sorted(by: { $0.sortOrder < $1.sortOrder }) {
            let sortedOccurrences = event.occurrenceList.sorted(by: { $0.timestamp < $1.timestamp })
            if sortedOccurrences.isEmpty {
                rows.append([event.name, event.subtitle ?? "", event.iconName, event.colorHex, ""])
            } else {
                let formatter = makeISOFormatter(fractional: true)
                for occ in sortedOccurrences {
                    rows.append([
                        event.name,
                        event.subtitle ?? "",
                        event.iconName,
                        event.colorHex,
                        formatter.string(from: occ.timestamp),
                    ])
                }
            }
        }
        let csv = rows.map { row in row.map(Self.escape).joined(separator: ",") }.joined(separator: "\n")
        return Data(csv.utf8)
    }

    // MARK: - Import

    static func `import`(data: Data) throws -> [CSVImportResult] {
        var text = String(decoding: data, as: UTF8.self)
        if text.hasPrefix("\u{FEFF}") { text.removeFirst() }

        let rows = parseRows(text)
        guard let header = rows.first, !rows.dropFirst().isEmpty else { throw ImportError.empty }

        let columns = header.map { $0.trimmingCharacters(in: .whitespaces).lowercased() }
        guard let nameIndex = columns.firstIndex(where: { $0 == "event_name" || $0 == "name" }) else {
            throw ImportError.missingNameColumn
        }
        let subtitleIndex = columns.firstIndex(where: { $0 == "event_subtitle" || $0 == "subtitle" })
        let iconIndex = columns.firstIndex(where: { $0 == "event_icon" || $0 == "icon" })
        let colorIndex = columns.firstIndex(where: { $0 == "event_color" || $0 == "color" })
        let timestampIndex = columns.firstIndex(where: { $0 == "occurrence_timestamp" || $0 == "timestamp" || $0 == "date" })

        var grouped: [String: CSVImportResult] = [:]
        for (offset, row) in rows.dropFirst().enumerated() {
            guard row.indices.contains(nameIndex) else { continue }
            let name = row[nameIndex].trimmingCharacters(in: .whitespaces)
            if name.isEmpty { continue }

            let subtitle = subtitleIndex.flatMap { row.indices.contains($0) ? row[$0] : nil }
                .flatMap { $0.isEmpty ? nil : $0 }
            let icon = iconIndex.flatMap { row.indices.contains($0) ? row[$0] : nil }
                .flatMap { $0.isEmpty ? nil : $0 }
            let color = colorIndex.flatMap { row.indices.contains($0) ? row[$0] : nil }
                .flatMap { $0.isEmpty ? nil : $0 }

            var timestamps = grouped[name]?.timestamps ?? []
            if let tsIdx = timestampIndex, row.indices.contains(tsIdx), !row[tsIdx].isEmpty {
                guard let date = parseDate(row[tsIdx]) else { throw ImportError.invalidRow(offset + 2) }
                timestamps.append(date)
            }

            grouped[name] = CSVImportResult(
                name: name,
                subtitle: subtitle ?? grouped[name]?.subtitle,
                iconName: icon ?? grouped[name]?.iconName,
                colorHex: color ?? grouped[name]?.colorHex,
                timestamps: timestamps
            )
        }
        return Array(grouped.values).sorted { $0.name < $1.name }
    }

    // MARK: - Parsing

    private static func parseDate(_ raw: String) -> Date? {
        let trimmed = raw.trimmingCharacters(in: .whitespaces)
        if let d = makeISOFormatter(fractional: true).date(from: trimmed) { return d }
        if let d = makeISOFormatter(fractional: false).date(from: trimmed) { return d }
        return nil
    }

    private static func parseRows(_ text: String) -> [[String]] {
        var rows: [[String]] = []
        var currentRow: [String] = []
        var currentField = ""
        var inQuotes = false
        var iterator = text.makeIterator()

        while let ch = iterator.next() {
            if inQuotes {
                if ch == "\"" {
                    if let next = iterator.next() {
                        if next == "\"" {
                            currentField.append("\"")
                        } else {
                            inQuotes = false
                            handleSeparator(next, currentField: &currentField, currentRow: &currentRow, rows: &rows)
                        }
                    } else {
                        inQuotes = false
                    }
                } else {
                    currentField.append(ch)
                }
            } else {
                if ch == "\"" && currentField.isEmpty {
                    inQuotes = true
                } else {
                    handleSeparator(ch, currentField: &currentField, currentRow: &currentRow, rows: &rows)
                }
            }
        }

        if !currentField.isEmpty || !currentRow.isEmpty {
            currentRow.append(currentField)
            rows.append(currentRow)
        }
        return rows.filter { !$0.allSatisfy { $0.isEmpty } }
    }

    private static func handleSeparator(
        _ ch: Character,
        currentField: inout String,
        currentRow: inout [String],
        rows: inout [[String]]
    ) {
        switch ch {
        case ",":
            currentRow.append(currentField)
            currentField = ""
        case "\n":
            currentRow.append(currentField)
            rows.append(currentRow)
            currentRow = []
            currentField = ""
        case "\r":
            break
        default:
            currentField.append(ch)
        }
    }

    private static func escape(_ field: String) -> String {
        if field.contains(",") || field.contains("\"") || field.contains("\n") {
            let escaped = field.replacingOccurrences(of: "\"", with: "\"\"")
            return "\"\(escaped)\""
        }
        return field
    }
}
