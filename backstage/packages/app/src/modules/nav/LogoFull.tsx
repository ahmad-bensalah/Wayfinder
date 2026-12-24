import { makeStyles } from '@material-ui/core';
import { LogoIcon } from './LogoIcon';

const useStyles = makeStyles({
  root: { display: 'flex', alignItems: 'center', gap: 10 },
  text: {
    color: '#ffffff',
    fontSize: 24,
    fontWeight: 700,
    letterSpacing: 0.5,
    fontFamily: 'Inter, -apple-system, "Segoe UI", Roboto, sans-serif',
  },
});

export const LogoFull = () => {
  const classes = useStyles();
  return (
    <div className={classes.root}>
      <LogoIcon />
      <span className={classes.text}>Wayfinder</span>
    </div>
  );
};
