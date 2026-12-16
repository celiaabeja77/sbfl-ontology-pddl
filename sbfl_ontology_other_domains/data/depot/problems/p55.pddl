(define (problem depot-55) (:domain depot)
 (:objects depot0 depot1 - depot distributor0 distributor1 - distributor truck0 - truck crate0 crate1 crate2 - crate pallet0 pallet1 pallet2 pallet3 - pallet hoist0 hoist1 hoist2 hoist3 - hoist)
 (:init (at truck0 depot0) (at pallet0 depot0) (at hoist0 depot0) (available hoist0) (at pallet1 depot1) (at hoist1 depot1) (available hoist1) (at pallet2 distributor0) (at hoist2 distributor0) (available hoist2) (at pallet3 distributor1) (at hoist3 distributor1) (available hoist3) (at crate0 depot0) (on crate0 pallet0) (at crate1 distributor0) (on crate1 pallet2) (at crate2 distributor1) (on crate2 pallet3) (clear crate0) (clear pallet1) (clear crate1) (clear crate2))
 (:goal (and (on crate2 pallet3) (on crate0 pallet1))))
