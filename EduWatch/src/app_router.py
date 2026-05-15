def role_home(role: int) -> str:
    if role == 0:
        return "/admin"
    if role == 2:
        return "/security"
    return "/monitoring"

