(define (problem blocks-10) (:domain blocks)
 (:objects b0 b1 b2 b3 b4 b5 b6)
 (:init (handempty) (ontable b6) (clear b0) (on b3 b6) (on b0 b3) (ontable b5) (clear b2) (on b2 b5) (ontable b1) (clear b1) (ontable b4) (clear b4))
 (:goal (and (on b0 b6))))
