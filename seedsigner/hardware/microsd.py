"""The application has no dedicated SeedSigner settings card."""
class MicroSD:
    is_inserted = False

    @classmethod
    def get_instance(cls):
        return cls()
