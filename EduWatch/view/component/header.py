from nicegui import ui


def render_header(title: str = "EduWatch VNUA"):
    with ui.row().classes("w-full items-center justify-between px-6 py-3 bg-white border-b border-gray-100"):
        ui.label(title).classes("font-bold text-[#37BD74]")
        with ui.row().classes("items-center gap-3"):
            ui.icon("notifications").classes("text-gray-500")
            ui.icon("settings").classes("text-gray-500")

