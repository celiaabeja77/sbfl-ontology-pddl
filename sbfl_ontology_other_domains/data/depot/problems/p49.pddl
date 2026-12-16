(define (problem depot-49) (:domain depot)
 (:objects depot0 depot1 - depot distributor0 - distributor truck0 truck1 - truck crate0 crate1 crate2 crate3 - crate pallet0 pallet1 pallet2 - pallet hoist0 hoist1 hoist2 - hoist)
 (:init (at truck0 depot0) (at truck1 distributor0) (at pallet0 depot0) (at hoist0 depot0) (available hoist0) (at pallet1 depot1) (at hoist1 depot1) (available hoist1) (at pallet2 distributor0) (at hoist2 distributor0) (available hoist2) (at crate0 distributor0) (on crate0 pallet2) (at crate1 depot1) (on crate1 pallet1) (at crate2 distributor0) (on crate2 crate0) (at crate3 depot1) (on crate3 crate1) (clear pallet0) (clear crate3) (clear crate2))
 (:goal (and (on crate1 crate2))))
