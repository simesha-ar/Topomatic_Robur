# -*- coding: utf-8 -*-
# Height Transfer v0.0.34

import System
import Topomatic
import clr

from robur import *

clr.AddReference("System.Windows.Forms")

from System.Windows.Forms import MessageBox
from System import Environment, DateTime
from System.IO import Directory, Path, StreamWriter
from System.Text import UTF8Encoding


from ht_robur.domain.point_transfer_planner import PointTransferPlanner
from ht_robur.domain.mesh_topology import MeshTopology
from ht_robur.reports.transfer_reports import TransferReports
from ht_robur.robur.undo_history import UndoHistory
from ht_robur.domain.projection_validator import ProjectionValidator
from ht_robur.robur.patch_editor import PatchEditor
from ht_robur.robur.surface_point_editor import SurfacePointEditor
from ht_robur.robur.structure_boundaries import StructureBoundaries
from ht_robur.robur.point_tagging import PointTagging
from ht_robur.application.transfer_transaction import TransferTransaction
from ht_robur.ui.transfer_dialogs import TransferDialogs
from ht_robur.diagnostics.robur_diagnostics import RoburDiagnostics
from ht_robur.diagnostics.editing_api_diagnostics import EditingApiDiagnostics
from ht_robur.diagnostics.transfer_replay import TransferReplay
from ht_robur.ui.donor_selection_dialog import DonorSelectionDialog
from ht_robur.application.height_transfer_workflow import HeightTransferWorkflow
from ht_robur.application.mesh_cleanup_workflow import MeshCleanupWorkflow


class HeightTransferModule(PyModule):

    def __init__(self):
        PyModule.__init__(self)
        self.planner = PointTransferPlanner()
        self.topology = MeshTopology()
        self.reports = TransferReports()
        self.undo = UndoHistory()
        self.projection = ProjectionValidator(self.topology)
        self.patches = PatchEditor(self.topology, self.undo)
        self.points = SurfacePointEditor(self.reports, self.undo)
        self.boundaries = StructureBoundaries(self.topology, self.undo, self.patches)
        self.tags = PointTagging(self.undo, self.patches, self.points, self.boundaries)
        self.transactions = TransferTransaction(
            self.topology,
            self.reports,
            self.undo,
            self.projection,
            self.patches,
            self.points,
            self.boundaries)
        self.dialogs = TransferDialogs(self, self.planner, self.topology)
        self.diagnostics = RoburDiagnostics(self, self.reports)
        self.editing_api = EditingApiDiagnostics(
            self,
            self.topology,
            self.undo,
            self.patches,
            self.points,
            self.boundaries,
            self.tags)
        self.replay = TransferReplay(
            self,
            self.topology,
            self.reports,
            self.undo,
            self.projection,
            self.patches,
            self.points,
            self.boundaries)
        self.donor_dialog = DonorSelectionDialog(self)
        self.transfer = HeightTransferWorkflow(
            self,
            self.planner,
            self.topology,
            self.reports,
            self.projection,
            self.patches,
            self.points,
            self.tags,
            self.transactions,
            self.dialogs)
        self.cleanup = MeshCleanupWorkflow(
            self,
            self.topology,
            self.reports,
            self.patches,
            self.transactions,
            self.dialogs)

    @cmd("ht_test")
    def act_test(self, args):

        MessageBox.Show(
            "Height Transfer v0.0.34: OK",
            "Robur Plugin"
        )

    @cmd("ht_info")
    def act_info(self, args):
        return self.diagnostics.inspect_active_surface(args)

    @cmd("ht_surfaces")
    def act_surfaces(self, args):
        return self.diagnostics.inspect_project_surfaces(args)

    @cmd("ht_models")
    def act_models(self, args):
        return self.diagnostics.inspect_models(args)

    @cmd("ht_donor")
    def act_donor(self, args):
        return self.donor_dialog.select_donor_surface(args)

    @cmd("ht_tag_selected")
    def act_tag_selected(self,args):
        return self.transfer.mark_selected_points(args)

    @cmd("ht_tag_probe")
    def act_tag_probe(self,args):
        return self.editing_api.probe_point_descriptions(args)

    @cmd("ht_edit_api")
    def act_edit_api(self, args):
        return self.editing_api.inspect_edit_api(args)

    @cmd("ht_patch_api")
    def act_patch_api(self, args):
        return self.editing_api.inspect_patch_api(args)

    @cmd("ht_edge_probe")
    def act_edge_probe(self,args):
        return self.editing_api.probe_boundary_edges(args)

    @cmd("ht_mesh_check")
    def act_mesh_check(self,args):
        self.cleanup.inspect_mesh(False)

    @cmd("ht_mesh_clean")
    def act_mesh_clean(self,args):
        self.cleanup.inspect_mesh(True)

    @cmd("ht_replay_probe")
    def act_replay_probe(self,args):
        return self.replay.replay_on_detached_surface(args)

    @cmd("ht_transfer")
    def act_transfer(self, args):
        return self.transfer.run(args)


def initialize():
    return HeightTransferModule().register("Height Transfer")
