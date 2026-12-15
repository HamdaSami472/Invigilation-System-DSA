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
});
