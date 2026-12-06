"""Multi-agent portfolio review, downstream of src/, agent/ and analytics/.

Dependency direction: review may import src, agent and analytics; nothing in
those packages imports review. The API is its only consumer. Every number in a
review comes from deterministic Python; models only classify supplied news and
choose which approved facts answer a question.
"""
