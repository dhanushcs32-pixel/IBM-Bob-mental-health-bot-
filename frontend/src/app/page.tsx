import ChatInterface from "@/components/chat/ChatInterface";

export default function ChatPage(): React.JSX.Element {
  return (
    <section aria-label="Empathetic chat interface">
      <h1 className="sr-only">MindBridge Chat</h1>
      <ChatInterface />
    </section>
  );
}
