from __future__ import annotations
import os
import uuid
from typing import Literal

from dotenv import load_dotenv
from pypdf import PdfReader

from langchain_core.documents import Document
from langchain_openai import AzureChatOpenAI
from langchain_experimental.graph_transformers import LLMGraphTransformer

from db.neo4j_conn import get_graph

load_dotenv()

def pdf_to_text(path: str) -> str:
    reader = PdfReader(path)
    parts = []
    for page in reader.pages:
        parts.append(page.extract_text() or "")
    return "\n".join(parts).strip()

def ingest_pdf_to_graph(
    pdf_path: str,
    doc_type: Literal["CV", "RFP"],
    source_id: str | None = None,
) -> dict:
    text = pdf_to_text(pdf_path)
    if not text:
        raise ValueError(f"PDF parsing produced empty text: {pdf_path}")

    source_id = source_id or f"{doc_type}-{uuid.uuid4().hex[:8]}"

    # LLM (Azure)
    llm = AzureChatOpenAI(
        azure_endpoint=os.environ["AZURE_OPENAI_ENDPOINT"],
        api_key=os.environ["AZURE_OPENAI_API_KEY"],
        api_version=os.environ["AZURE_OPENAI_API_VERSION"],
        azure_deployment=os.environ["AZURE_OPENAI_DEPLOYMENT"],
    )

    # Dokument do transformera
    doc = Document(
        page_content=text,
        metadata={"source_id": source_id, "doc_type": doc_type, "path": os.path.basename(pdf_path)},
    )

    # Transformer: z tekstu robi GraphDocument (nodes/relationships)
    transformer = LLMGraphTransformer(llm=llm)

    graph_docs = transformer.convert_to_graph_documents([doc])

    # Upsert do Neo4j
    graph = get_graph()
    graph.add_graph_documents(
        graph_docs,
        baseEntityLabel=True,     # dodaje etykietę "Entity"
        include_source=True,      # dodaje node Source z cytowaniem
    )

    return {
        "source_id": source_id,
        "doc_type": doc_type,
        "chars": len(text),
        "graph_documents": len(graph_docs),
    }

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--pdf", required=True)
    parser.add_argument("--type", required=True, choices=["CV", "RFP"])
    args = parser.parse_args()

    res = ingest_pdf_to_graph(args.pdf, args.type)
    print(res)
