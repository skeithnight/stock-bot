# Skill System Specification

The Skill System decouples capabilities from agents, allowing skills to be shared, versioned, and independently tested.

## 1. Base Skill Architecture
Every Skill inherits from a generic `BaseSkill` class.
```python
class BaseSkill(ABC):
    @abstractmethod
    def validate_inputs(self, **kwargs) -> bool: pass
    
    @abstractmethod
    def execute(self, **kwargs) -> dict: pass
    
    @abstractmethod
    def handle_failure(self, error: Exception) -> dict: pass
```

## 2. Layers of a Skill
- **Validation Layer**: Uses Pydantic to strictly validate inputs before execution. Prevents hallucinated arguments from LLMs.
- **Prompt Layer** (For LLM-backed skills): Contains versioned prompt templates (e.g., `prompts/sentiment_v2.txt`).
- **Tool Layer** (For deterministic skills): Wraps Python libraries (e.g., `pandas-ta`, `scipy.stats`).
- **Memory Layer**: Short-term caching mechanism (e.g., Redis TTL) so a skill doesn't repeatedly compute the same indicator for the same timestamp.

## 3. Skill Lifecycle
1. **Registration**: Skill is registered in the Agent's capability registry on boot.
2. **Invocation**: Agent decides to use a skill based on its ReAct/Plan-and-Solve loop.
3. **Execution**: Skill validates input, performs computation/API call, and returns structured JSON.
4. **Observation**: Agent observes the result and decides the next action.

## 4. Specific Skill Details
**`risk-management-skill`**
- *Purpose*: Calculate portfolio VaR.
- *Inputs*: `portfolio_holdings` (List[Dict]), `confidence_level` (Float).
- *Outputs*: `{"var_amount": 5000, "cvar_amount": 6500}`.
- *Dependencies*: `scipy.stats.norm`, `numpy`.
- *Validation*: `confidence_level` must be between 0.90 and 0.99.

**`news-intelligence-skill`**
- *Purpose*: Extract sentiment and impact severity from text.
- *Inputs*: `news_body` (String).
- *Outputs*: `{"sentiment": "POSITIVE", "score": 0.85, "impact_severity": 7}`.
- *Prompt*: "Analyze the financial impact of this news on the Indonesian market..."
- *Memory*: Caches URL hash to prevent re-processing identical articles.
