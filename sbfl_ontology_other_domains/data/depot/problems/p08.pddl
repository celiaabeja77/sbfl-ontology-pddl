(define (problem depot-8) (:domain depot)
 (:objects depot0 - depot distributor0 distributor1 - distributor truck0 - truck crate0 crate1 crate2 crate3 - crate pallet0 pallet1 pallet2 - pallet hoist0 hoist1 hoist2 - hoist)
 (:init (at truck0 depot0) (at pallet0 depot0) (at hoist0 depot0) (available hoist0) (at pallet1 distributor0) (at hoist1 distributor0) (available hoist1) (at pallet2 distributor1) (at hoist2 distributor1) (available hoist2) (at crate0 distributor0) (on crate0 pallet1) (at crate1 distributor1) (on crate1 pallet2) (at crate2 distributor1) (on crate2 crate1) (at crate3 distributor1) (on crate3 crate2) (clear pallet0) (clear crate0) (clear crate3))
 (:goal (and (on crate1 pallet2) (on crate0 crate2))))
