"""Chat service for the Mutual Fund FAQ Assistant.

Implements the Stage 0-3 pipeline from rag_architecture.md §3:
  guardrails -> retrieval -> generation -> validation/formatting
Entry point: `uvicorn chatbot.app:app`
"""
