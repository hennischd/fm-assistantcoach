// Adapted from MCPFM (MIT, Copyright (c) 2026 Leo Paradowski), see NOTICE.md.
// Copyright (C) 2026 Henning Dillenberger. GNU GPL version 3, see LICENSE.
// Additional permission under GNU GPL version 3 section 7: see LICENSE-EXCEPTION.md.
namespace CoTrainer.Plugin.Data;

// What of a binding's value to keep once its request is gone, to read further from it.
internal enum PropertyCapture
{
    None,

    // The value itself, e.g. a record further requests read properties of.
    Value,

    // The items of a list-valued path, e.g. the players a request then runs once for each.
    Items
}
