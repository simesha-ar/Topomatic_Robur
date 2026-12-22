# -*- coding: utf-8 -*-


class UndoHistory(object):

    def undo_command_count(self, tm):
        tx = tm.CurrentTransaction
        if tx is None:
            raise RuntimeError("No current transaction for patch write")
        return sum(1 for c in tx.GetAllCommands())
