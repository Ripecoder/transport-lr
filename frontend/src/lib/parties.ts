import type { Party } from "@/types";

export function formatPartyAddress(party: Pick<Party, "address_line_1" | "address_line_2" | "address_line_3" | "city" | "state" | "pincode">): string {
  const lines = [party.address_line_1, party.address_line_2, party.address_line_3].filter(Boolean) as string[];
  const tail = [party.city, party.state, party.pincode].filter(Boolean).join(" ");
  if (tail) lines.push(tail);
  return lines.join(", ");
}
