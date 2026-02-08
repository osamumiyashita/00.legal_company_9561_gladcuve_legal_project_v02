/* GladCube Legal - Client-side Application Logic */

/**
 * POST to /api/update to re-import Excel data.
 * Updates the page content on success.
 */
async function updateData() {
    const btn = document.getElementById("btnUpdate");
    const msg = document.getElementById("statusMsg");

    btn.disabled = true;
    msg.textContent = "更新中...";
    msg.className = "status-message info";

    try {
        const res = await fetch("/api/update", { method: "POST" });
        const data = await res.json();

        if (data.success) {
            if (data.has_changes) {
                msg.textContent =
                    "更新完了: " +
                    data.changes.new + "件追加, " +
                    data.changes.updated + "件変更, " +
                    data.changes.deleted + "件削除";
                msg.className = "status-message success";
                // Reload page to show updated data
                setTimeout(function() { window.location.reload(); }, 1500);
            } else {
                msg.textContent = "変更なし - データは最新です";
                msg.className = "status-message info";
            }
        } else {
            msg.textContent = "エラー: " + (data.error || "不明なエラー");
            msg.className = "status-message error";
        }
    } catch (err) {
        msg.textContent = "接続エラー: サーバーに接続できません";
        msg.className = "status-message error";
    } finally {
        btn.disabled = false;
    }
}

/**
 * Load a historical version by timestamp from the dropdown.
 */
async function viewVersion() {
    var select = document.getElementById("timestampSelect");
    var timestamp = select.value;
    var msg = document.getElementById("statusMsg");
    var btn = document.getElementById("btnView");

    if (timestamp === "latest") {
        window.location.href = "/";
        return;
    }

    btn.disabled = true;
    msg.textContent = "バージョン読込中...";
    msg.className = "status-message info";

    try {
        var res = await fetch("/api/view?timestamp=" + encodeURIComponent(timestamp));
        if (res.ok) {
            var html = await res.text();
            document.open();
            document.write(html);
            document.close();
        } else {
            msg.textContent = "バージョン読込エラー";
            msg.className = "status-message error";
        }
    } catch (err) {
        msg.textContent = "接続エラー: サーバーに接続できません";
        msg.className = "status-message error";
    } finally {
        btn.disabled = false;
    }
}
