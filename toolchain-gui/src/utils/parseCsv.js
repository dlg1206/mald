// A helper function that takes raw CSV text and converts it into an array of row objects.
// Each row becomes an object where keys = headers and values = cell contents.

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