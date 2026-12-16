(define (problem depot-4) (:domain depot)
 (:objects depot0 depot1 - depot distributor0 - distributor truck0 truck1 - truck crate0 crate1 crate2 - crate pallet0 pallet1 pallet2 - pallet hoist0 hoist1 hoist2 - hoist)
 (:init (at truck0 distributor0) (at truck1 depot1) (at pallet0 depot0) (at hoist0 depot0) (available hoist0) (at pallet1 depot1) (at hoist1 depot1) (available hoist1) (at pallet2 distributor0) (at hoist2 distributor0) (available hoist2) (at crate0 depot0) (on crate0 pallet0) (at crate1 depot0) (on crate1 crate0) (at crate2 depot1) (on crate2 pallet1) (clear crate1) (clear crate2) (clear pallet2))
 (:goal (and (on crate0 pallet2) (on crate2 pallet0) (on crate1 crate0))))
