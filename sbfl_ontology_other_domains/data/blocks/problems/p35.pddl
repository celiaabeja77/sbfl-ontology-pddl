(define (problem blocks-35) (:domain blocks)
 (:objects b0 b1 b2 b3 b4 b5 b6)
 (:init (handempty) (ontable b1) (clear b6) (on b3 b1) (on b5 b3) (on b6 b5) (ontable b0) (clear b2) (on b2 b0) (ontable b4) (clear b4))
 (:goal (and (on b3 b0) (on b4 b1) (on b0 b6))))
