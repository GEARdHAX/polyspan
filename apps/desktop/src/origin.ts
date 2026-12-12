// Match both identities. A nested frame can have the same URL as the top frame.
export function ownsFrame(
  view: { mainFrame: { url: string } },
  event: { sender: object; senderFrame: { url: string } | null },
  page: string,
) {
  const frame = event.senderFrame;
  return event.sender === view && frame !== null && frame === view.mainFrame && frame.url === page;
}
