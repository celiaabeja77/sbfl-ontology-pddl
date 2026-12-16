(define (problem depot-34) (:domain depot)
 (:objects depot0 depot1 - depot distributor0 - distributor truck0 truck1 - truck crate0 crate1 - crate pallet0 pallet1 pallet2 - pallet hoist0 hoist1 hoist2 - hoist)
 (:init (at truck0 depot0) (at truck1 depot0) (at pallet0 depot0) (at hoist0 depot0) (available hoist0) (at pallet1 depot1) (at hoist1 depot1) (available hoist1) (at pallet2 distributor0) (at hoist2 distributor0) (available hoist2) (at crate0 depot1) (on crate0 pallet1) (at crate1 distributor0) (on crate1 pallet2) (clear pallet0) (clear crate0) (clear crate1))
 (:goal (and (on crate1 pallet1) (on crate0 crate1))))
