(define (problem depot-14) (:domain depot)
 (:objects depot0 - depot distributor0 - distributor truck0 - truck crate0 crate1 crate2 crate3 - crate pallet0 pallet1 - pallet hoist0 hoist1 - hoist)
 (:init (at truck0 depot0) (at pallet0 depot0) (at hoist0 depot0) (available hoist0) (at pallet1 distributor0) (at hoist1 distributor0) (available hoist1) (at crate0 distributor0) (on crate0 pallet1) (at crate1 distributor0) (on crate1 crate0) (at crate2 distributor0) (on crate2 crate1) (at crate3 depot0) (on crate3 pallet0) (clear crate3) (clear crate2))
 (:goal (and (on crate1 pallet0) (on crate0 pallet1) (on crate3 crate1))))
