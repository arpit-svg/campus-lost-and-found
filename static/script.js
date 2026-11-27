// script.js - small helper scripts used on some pages

document.addEventListener("DOMContentLoaded", function () {

    // 1. ask before deleting anything
    document.querySelectorAll(".confirm-delete").forEach(function (form) {
        form.addEventListener("submit", function (e) {
            if (!confirm("Are you sure you want to delete this?")) {
                e.preventDefault();
            }
        });
    });

    // 2. show preview of the selected image on report page
    var imageInput = document.getElementById("image");
    var preview = document.getElementById("preview");
    if (imageInput && preview) {
        imageInput.addEventListener("change", function () {
            var file = imageInput.files[0];
            if (!file) {
                preview.classList.add("d-none");
                return;
            }
            if (file.size > 5 * 1024 * 1024) {
                alert("Image is bigger than 5 MB, please choose a smaller one.");
                imageInput.value = "";
                preview.classList.add("d-none");
                return;
            }
            preview.src = URL.createObjectURL(file);
            preview.classList.remove("d-none");
        });
    }

    // 3. don't allow future dates
    var dateInput = document.getElementById("date");
    if (dateInput) {
        dateInput.max = new Date().toISOString().split("T")[0];
    }

    // 4. quick filter for tables in admin panel
    document.querySelectorAll(".table-filter").forEach(function (input) {
        input.addEventListener("keyup", function () {
            var text = input.value.toLowerCase();
            var rows = document.querySelectorAll("#" + input.dataset.table + " tbody tr");
            rows.forEach(function (row) {
                row.style.display = row.innerText.toLowerCase().includes(text) ? "" : "none";
            });
        });
    });
});
