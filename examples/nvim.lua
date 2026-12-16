-- Load from init.lua, or use nvim --clean -u examples/nvim.lua examples/demo.nft.
vim.filetype.add({
  extension = { nft = "nftables" },
  filename = { ["nftables.conf"] = "nftables" },
})

local port = vim.env.NFTABLES_LSP_DEBUG_PORT
local cmd
if port then
  cmd = vim.lsp.rpc.connect("127.0.0.1", assert(tonumber(port), "Expected a numeric debug port"))
elseif vim.env.NFTABLES_LSP_PYTHON then
  cmd = { vim.env.NFTABLES_LSP_PYTHON, "-m", "nftables_lsp", "--stdio" }
else
  cmd = { "nftables-lsp", "--stdio" }
end

vim.api.nvim_create_autocmd("FileType", {
  group = vim.api.nvim_create_augroup("NftablesLsp", { clear = true }),
  pattern = "nftables",
  callback = function(event)
    local file = vim.api.nvim_buf_get_name(event.buf)
    vim.lsp.start({
      name = "nftables-lsp",
      cmd = cmd,
      root_dir = vim.fs.root(file, ".git") or vim.fs.dirname(file),
    }, { bufnr = event.buf })
  end,
})
