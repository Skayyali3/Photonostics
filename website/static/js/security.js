const csrfToken = document.querySelector('meta[name="csrf-token"]')?.content;

function showAlert(el, message, isError) {
    el.textContent = message;
    el.hidden = false;
    el.classList.toggle("is-error", isError);
    el.classList.toggle("is-success", !isError);
}

function hideAlert(el) {
    el.hidden = true;
    el.classList.remove("is-error", "is-success");
}

async function postForm(url, fields) {
    const body = new URLSearchParams(fields);

    const response = await fetch(url, {
        method: "POST",
        headers: {
            "Content-Type": "application/x-www-form-urlencoded",
            "X-Requested-With": "XMLHttpRequest",
            "X-CSRFToken": csrfToken || ""
        },
        body
    });

    let data = null;
    try {
        data = await response.json();
    } catch (err) {
        data = null;
    }

    return { ok: response.ok, status: response.status, data };
}

function setLoading(button, loading, idleText) {
    button.disabled = loading;
    button.querySelector(".button-text").textContent = loading ? "Working…" : idleText;
}

function setupToggle(toggleBtn, form, cancelBtn, alertEl) {
    toggleBtn.addEventListener("click", function () {
        toggleBtn.hidden = true;
        form.hidden = false;
        const firstInput = form.querySelector("input");
        if (firstInput) firstInput.focus();
    });

    cancelBtn.addEventListener("click", function () {
        form.reset();
        hideAlert(alertEl);
        form.hidden = true;
        toggleBtn.hidden = false;
    });
}

// Change password
const passwordToggle = document.getElementById("password-toggle");
const passwordForm = document.getElementById("change-password-form");
const passwordCancel = document.getElementById("password-cancel");
const passwordAlert = document.getElementById("password-alert");
const passwordSubmit = document.getElementById("password-submit");

setupToggle(passwordToggle, passwordForm, passwordCancel, passwordAlert);

passwordForm.addEventListener("submit", async function (event) {
    event.preventDefault();
    hideAlert(passwordAlert);

    const currentPassword = document.getElementById("current-password").value;
    const newPassword = document.getElementById("new-password").value;
    const confirmPassword = document.getElementById("confirm-password").value;

    if (newPassword.length < 8) {
        showAlert(passwordAlert, "New password must be at least 8 characters.", true);
        return;
    }

    if (newPassword !== confirmPassword) {
        showAlert(passwordAlert, "New password and confirmation do not match.", true);
        return;
    }

    setLoading(passwordSubmit, true, "Save password");

    const { ok, status, data } = await postForm("/change_password", {
        current_password: currentPassword,
        new_password: newPassword
    });

    setLoading(passwordSubmit, false, "Save password");

    if (ok && data && data.success) {
        showAlert(passwordAlert, data.message || "Password updated.", false);
        passwordForm.reset();
        return;
    }

    if (status === 429) {
        showAlert(passwordAlert, "Too many attempts. Try again later.", true);
        return;
    }

    showAlert(passwordAlert, (data && data.error) || "Something went wrong. Try again.", true);
});

// Delete account
const deleteToggle = document.getElementById("delete-toggle");
const deleteForm = document.getElementById("delete-account-form");
const deleteCancel = document.getElementById("delete-cancel");
const deleteAlert = document.getElementById("delete-alert");
const deleteSubmit = document.getElementById("delete-submit");
const deleteCheckbox = document.getElementById("delete-confirm-checkbox");

setupToggle(deleteToggle, deleteForm, deleteCancel, deleteAlert);

deleteForm.addEventListener("submit", async function (event) {
    event.preventDefault();
    hideAlert(deleteAlert);

    if (!deleteCheckbox.checked) {
        showAlert(deleteAlert, "Please confirm you understand this cannot be undone.", true);
        return;
    }

    const currentPassword = document.getElementById("delete-password").value;

    setLoading(deleteSubmit, true, "Delete my account");

    const { ok, status, data } = await postForm("/delete_account", {
        current_password: currentPassword
    });

    if (ok && data && data.success) {
        showAlert(deleteAlert, data.message || "Account scheduled for deletion.", false);
        deleteSubmit.disabled = true;
        setTimeout(function () {
            window.location.href = "/";
        }, 3000);
        return;
    }

    setLoading(deleteSubmit, false, "Delete my account");

    if (status === 429) {
        showAlert(deleteAlert, "Too many attempts. Try again later.", true);
        return;
    }

    showAlert(deleteAlert, (data && data.error) || "Something went wrong. Try again.", true);
});