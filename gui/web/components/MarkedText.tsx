/** `text` の中の `words`(英字の大小は分けない)に印を付けて出す */
export default function MarkedText({ text, words }: { text: string; words: string[] }) {
  if (words.length === 0) return text;
  // 重なる言葉(「本」と「本屋」)は長い方に印を付ける。split は、( ) で囲んだ区切り(当てはまった言葉)を奇数番目に残す
  const pattern = [...words].sort((a, b) => b.length - a.length).map((word) => word.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")).join("|");
  return text.split(new RegExp(`(${pattern})`, "i")).map((part, i) => (i % 2 === 1 ? <mark key={i}>{part}</mark> : part));
}
