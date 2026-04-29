# Architecture Notes

## Core Flow

1. The user submits a `ChoreInput` from web, Android, or Wear.
2. The client sends text, transcript, and short-lived image/audio payloads or references to the backend.
3. The backend normalizes the input and calls the model adapter.
4. The model returns flash card proposals as structured JSON.
5. The client shows cards for review.
6. External writes stay behind explicit user approval.

## Data Contracts

```ts
type ChoreInput = {
  id: string
  type: "text" | "audio" | "image" | "mixed"
  text?: string
  transcript?: string
  imageRefs?: string[]
  createdAt: string
  source: "web" | "android" | "wear"
}
```

```ts
type FlashCard = {
  id: string
  title: string
  reason: string
  actionType: "chore" | "reminder" | "shopping" | "email_followup" | "note_review"
  steps: string[]
  priority: "low" | "medium" | "high"
  dueAt?: string
  sourceRefs: SourceRef[]
  confidence: number
  status: "new" | "approved" | "snoozed" | "done" | "dismissed"
}
```

## Privacy Defaults

- No passive listening.
- Camera and microphone sessions are user-initiated.
- Raw audio/images should be deleted after processing unless the user saves them.
- Each session input can be deleted independently.
- Connected context sources should be individually toggleable.

## Production Gaps

- Add OAuth, encrypted token storage, and real Gmail/Calendar/Tasks sync.
- Add persistent database storage.
- Add a real ASR path for long audio when Gemma audio limits are insufficient.
- Add safety filters and schema validation around model tool calls.
- Complete Android foreground service and notification scheduling.
