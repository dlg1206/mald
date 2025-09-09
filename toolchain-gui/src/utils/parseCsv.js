// This utility function converts a raw CSV string into an array of objects.
// Each object represents a row with keys based on the CSV header.

export function parseCsv(csvText) {
    const [headerLine, ...lines] = csvText.trim().split("\n");
    const headers = headerLine.split(",");

    return lines.map(line => {
        const values = line.split(",");
        return headers.reduce((obj, header, i) => {
            obj[header] = values[i];
            return obj;
        }, {});
    });
}
  