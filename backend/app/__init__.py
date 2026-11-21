"""HireFlow AI backend package."""
import warnings

# LangGraph/LangChain emit a pending-deprecation notice about serializer defaults on import.
# It is not actionable for this app and LangChain forces it past normal filters, so hide only that message.
_show = warnings.showwarning


def _quiet_showwarning(message, category, filename, lineno, file=None, line=None):
    if "allowed_objects" in str(message):
        return
    _show(message, category, filename, lineno, file, line)


warnings.showwarning = _quiet_showwarning
