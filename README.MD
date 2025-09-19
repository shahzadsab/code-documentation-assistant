# Code Documentation Assistant: Architecture & Implementation Guide

## System Architecture
```
    ┌───────────────────────────────────────────────────────────────────────────────┐
    │                          Code Documentation Assistant                         │   
    ├─────────────┬───────────────────────┬───────────────────────┬─────────────────┤   
    │  CLI        │  Documentation        │  RAG Pipeline         │  Knowledge      │   
    │  Interface  │  Generation System    │  Components           │  Base           │   
    ├─────────────┼───────────────────────┼───────────────────────┼─────────────────┤   
    │             │  ┌─────────────────┐  │  ┌─────────────────┐  │  ┌────────┐     │   
    │  cli.py     │  │  Parser Agent   │  │  │  Vector Store   │  │  │ Code   │     │   
    │             │  │  (code parsing) │  │  │  (indexing)     │  │  │ Base   │     │   
    │             │  └────────┬────────┘  │  └────────┬────────┘  │  └────────┘     │   
    │             │           │           │           │           │                 │   
    │             │  ┌────────▼────────┐  │  ┌────────▼────────┐  │  ┌────────┐     │   
    │             │  │  Generator      │  │  │  LLM Router     │  │  │  Doc   │     │   
    │             │  │  Agent          │  │  │ (model selection│  │  │  Chunks│     │   
    │             │  └────────┬────────┘  │  │  & prompt mgmt) │  │  └────────┘     │   
    │             │           │           │  └────────┬────────┘  │                 │   
    │             │  ┌────────▼────────┐  │  ┌────────▼────────┐  │                 │   
    │             │  │  Consistency    │  │  │  Prompt         │  │                 │   
    │             │  │  Agent          │  │  │  Templates      │  │                 │   
    │             │  └─────────────────┘  │  └─────────────────┘  │                 │   
    └─────────────┴───────────────────────┴───────────────────────┴─────────────────┘   
```
### Setup Notes
clone the repo and then create uv venv environment as and activate it
```
uv venv
source .venv/bin/activate
```

### Install package
`uv pip install -e .`
### Uninstall Package 
`uv pip uninstall doc-assistant`

## Doc Help
`doc-assistant --help`
## Project Indexing
`doc-assistant index --root-dir ./your-project/src`
## Generate Documentation
`doc-assistant generate --target ./your-project/src --output docs`
## Check Documentation Quality
`doc-assistant check --target ./your-project/src`

# Advanced Usage
## Generate Documentation for Specific Files
`doc-assistant generate --target ./your-project/src/utils.py`
## Force Regeneration of All Documentation
`doc-assistant generate --target ./your-project --force`
## Use Different Style Guide
`doc-assistant generate --target ./your-project --style-guide numpy`

