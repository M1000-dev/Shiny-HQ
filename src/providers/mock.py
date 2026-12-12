class MockProvider:
    simulated=True
    def __init__(self, responses): self.responses=iter(responses)
    def generate(self, profile, system, prompt, schema):
        return next(self.responses)
