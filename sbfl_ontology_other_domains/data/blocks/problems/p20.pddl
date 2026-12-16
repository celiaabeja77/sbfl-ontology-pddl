(define (problem blocks-20) (:domain blocks)
 (:objects b0 b1 b2 b3 b4 b5 b6)
 (:init (handempty) (ontable b1) (clear b5) (on b5 b1) (ontable b3) (clear b4) (on b4 b3) (ontable b6) (clear b2) (on b2 b6) (ontable b0) (clear b0))
 (:goal (and (on b2 b1) (on b3 b2))))
