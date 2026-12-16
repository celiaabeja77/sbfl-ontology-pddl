(define (problem blocks-5) (:domain blocks)
 (:objects b0 b1 b2 b3 b4 b5 b6)
 (:init (handempty) (ontable b0) (clear b4) (on b3 b0) (on b1 b3) (on b4 b1) (ontable b5) (clear b2) (on b2 b5) (ontable b6) (clear b6))
 (:goal (and (on b2 b3) (on b6 b5) (on b1 b2))))
