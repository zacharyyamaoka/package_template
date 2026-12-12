# Contract

What goes in, what comes out, and what it refuses. Anything a caller may rely on is written here; anything not
written here may change. Redraw the diagram with this package's real inputs, outputs and refusals.

```mermaid
flowchart LR
  given([What a caller hands in]) --> package[This package]
  package --> returned([What it promises back])
  package -.-> refused{{What it refuses, and the error it says}}
```

## In

## Out

## Refuses (and says why)
