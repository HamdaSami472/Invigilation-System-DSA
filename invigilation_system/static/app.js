document.addEventListener("DOMContentLoaded", function () {
    var confirmForms = document.querySelectorAll("form[data-confirm]");
    for (var i = 0; i < confirmForms.length; i++) {
        confirmForms[i].addEventListener("submit", function (event) {
            var message = event.currentTarget.getAttribute("data-confirm");
            if (!window.confirm(message)) {
                event.preventDefault();
            }
        });
    }

    var menuToggle = document.getElementById("menu-toggle");
    var sidebar = document.getElementById("sidebar");
    var backdrop = document.getElementById("sidebar-backdrop");

    function closeSidebar() {
        if (sidebar) {
            sidebar.classList.remove("open");
        }
        if (backdrop) {
            backdrop.classList.remove("open");
        }
        if (menuToggle) {
            menuToggle.setAttribute("aria-expanded", "false");
        }
    }

    if (menuToggle && sidebar && backdrop) {
        menuToggle.addEventListener("click", function () {
            var isOpen = sidebar.classList.toggle("open");
            backdrop.classList.toggle("open", isOpen);
            menuToggle.setAttribute("aria-expanded", isOpen ? "true" : "false");
        });

        backdrop.addEventListener("click", closeSidebar);

        document.addEventListener("keydown", function (event) {
            if (event.key === "Escape") {
                closeSidebar();
            }
        });

        window.addEventListener("resize", function () {
            if (window.innerWidth > 900) {
                closeSidebar();
            }
        });
    }

    var dayNames = ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"];
    var dateInputs = document.querySelectorAll("input[data-day-target]");

    function syncDayFromDate(dateInput) {
        var targetId = dateInput.getAttribute("data-day-target");
        var dayInput = document.getElementById(targetId);
        if (!dayInput) {
            return;
        }
        var rawDate = dateInput.value.trim();
        if (rawDate === "") {
            dayInput.value = "";
            return;
        }
        var parsedDate = new Date(rawDate + "T00:00:00");
        if (isNaN(parsedDate.getTime())) {
            dayInput.value = "";
            return;
        }
        dayInput.value = dayNames[parsedDate.getDay()];
    }

    for (var j = 0; j < dateInputs.length; j++) {
        (function (input) {
            if (input.value.trim() !== "") {
                syncDayFromDate(input);
            }
            input.addEventListener("change", function () {
                syncDayFromDate(input);
            });
            input.addEventListener("input", function () {
                syncDayFromDate(input);
            });
        })(dateInputs[j]);
    }
});
